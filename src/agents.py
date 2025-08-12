from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory, jsonify
import os
import json
import openai
from werkzeug.utils import secure_filename
from datetime import datetime
import base64
import mimetypes
import logging
from logging.handlers import RotatingFileHandler

# Configure logging
def setup_logger():
    """Setup and configure the logger"""
    logger = logging.getLogger('smart_upload_agents')
    logger.setLevel(logging.DEBUG)
    
    # Create logs directory if it doesn't exist
    os.makedirs('logs', exist_ok=True)
    
    # File handler with rotation
    file_handler = RotatingFileHandler(
        'logs/agents.log', 
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5
    )
    file_handler.setLevel(logging.DEBUG)
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    
    # Formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s'
    )
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)
    
    # Add handlers
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger
logger = setup_logger()
app = Flask(__name__)
app.secret_key = 'your-secret-key-here'  # Change this to a secure secret key

# Configuration
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'doc', 'docx', 'xls', 'xlsx', 'zip', 'rar', 'csv'}

# Create uploads directory if it doesn't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# OpenAI Configuration (you'll need to set your API key)
# Set your OpenAI API key as an environment variable: export OPENAI_API_KEY="your-api-key"
client = openai.OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def encode_file_to_base64(file_path):
    """Encode file to base64 for OpenAI API"""
    with open(file_path, "rb") as file:
        return base64.b64encode(file.read()).decode('utf-8')

def get_mime_type(file_path):
    """Get MIME type of file"""
    mime_type, _ = mimetypes.guess_type(file_path)
    return mime_type or 'application/octet-stream'

def map_headers_to_standard_payment_fields(extracted_headers, filename):
    """Map extracted headers to standardized payment and invoice fields"""
    logger.info(f"Starting header mapping for file: {filename}")
    logger.info(f"Extracted headers: {extracted_headers}")
    
    try:
        # Standard field mapping
        standard_fields = [
            "paymentId", 
            "paymentDate",
            "paymentAmount",
            "paymentCurrency",
            "supplierId",
            "supplierAddressName",
            "paymentMemo"
        ]

        
        # Create mapping prompt for both payment and invoice fields
        prompt = f"""
        Map the following extracted headers from file '{filename}' to the standardized payment fields.
        
        Extracted Headers: {extracted_headers}
        
        Standard Fields to map to:
        {standard_fields}
        
        Please provide a JSON response with the following structure:
        {{
            "header_mapping": {{
                "paymentId": "actual_header_name_or_N/A", 
                "paymentDate": "actual_header_name_or_N/A",
                "paymentAmount": "actual_header_name_or_N/A",
                "paymentCurrency": "actual_header_name_or_N/A",
                "supplierId": "actual_header_name_or_N/A",
                "supplierAddressName": "actual_header_name_or_N/A",
                "paymentMemo": "actual_header_name_or_N/A",
                "voucherNumber": "actual_header_name_or_N/A",
                "invoiceId": "actual_header_name_or_N/A",
                "purchaseOrder": "actual_header_name_or_N/A",
                "invoiceDate": "actual_header_name_or_N/A",
                "invoiceDueAmount": "actual_header_name_or_N/A",
                "grossAmount": "actual_header_name_or_N/A",
                "discountAmount": "actual_header_name_or_N/A",
                "netAmount": "actual_header_name_or_N/A"
            }},
            "mapping_confidence": {{
                "high_confidence_mappings": ["list_of_fields_with_high_confidence"],
                "medium_confidence_mappings": ["list_of_fields_with_medium_confidence"],
                "low_confidence_mappings": ["list_of_fields_with_low_confidence"]
            }},
            "unmapped_headers": ["list_of_extracted_headers_that_could_not_be_mapped"],
            "mapping_summary": "Brief summary of the mapping process and any issues encountered"
        }}
        
        IMPORTANT MAPPING RULES:
        1. Replace "actual_header_name_or_N/A" with the EXACT header name from the extracted headers list, or "N/A" if no match is found
        2. Map headers based on semantic similarity and common payment/invoice field names
        3. Map every header, even if the match is weak - make your best guess
        4. Use "N/A" ONLY for fields that cannot be mapped to any extracted header
        5. Consider these common variations:
           - "Check #", "Check No", "Payment #" -> "paymentId"
           - "Date", "Payment Date", "Transaction Date" -> "paymentDate"
           - "Amount", "Payment Amount", "Gross Amount" -> "paymentAmount"
           - "Currency", "ISOCurr", "Curr" -> "paymentCurrency"
           - "Vendor Name", "Supplier Name", "Paid To" -> "supplierId"
           - "Vendor Address", "Supplier Address" -> "supplierAddressName"
           - "Memo", "Notes", "Description", "Status" -> "paymentMemo"
           - "Invoice #", "Invoice Number", "Inv No" -> "invoiceId"
           - "Voucher #", "Voucher Number", "Voucher" -> "voucherNumber"
           - "PO #", "Purchase Order", "PO Number" -> "purchaseOrder"
           - "Invoice Date", "Inv Date" -> "invoiceDate"
           - "Due Date", "Due Amount", "Amount Due" -> "invoiceDueAmount"
           - "Gross Amount", "Total", "Gross" -> "grossAmount"
           - "Discount", "Discount Amount" -> "discountAmount"
           - "Net Amount", "Net Total", "Net" -> "netAmount"
        
        6. Use semantic similarity and business context to map fields, not just exact string matches
        7. If multiple headers could match, choose the most relevant one
        8. If no suitable header is found, use "N/A"
        
        EXAMPLE:
        If extracted headers are: ["Invoice #", "Date", "Vendor Name", "Amount", "Status"]
        Then mapping should be:
        {{
            "header_mapping": {{
                "paymentId": "N/A",
                "paymentDate": "Date",
                "paymentAmount": "Amount",
                "paymentCurrency": "N/A",
                "supplierId": "Vendor Name",
                "supplierAddressName": "N/A",
                "paymentMemo": "Status",
                "voucherNumber": "N/A",
                "invoiceId": "Invoice #",
                "purchaseOrder": "N/A",
                "invoiceDate": "Date",
                "invoiceDueAmount": "N/A",
                "grossAmount": "Amount",
                "discountAmount": "N/A",
                "netAmount": "N/A"
            }}
        }}
        """
         # 9. Prefer exact matches, then synonyms, then partial/fuzzy matches.
        # 10. If no suitable header is found, use "N/A".
        # 13. Known synonyms or business terms for the standard field (e.g., for "paymentMemo", also check for "Memo", "Notes", "Description").
        # 14. Partial match (substring, case-insensitive).
        # 15. Semantic similarity (headers with similar meaning in business/finance context).
        # 16. If multiple headers match, select the most relevant one.
        # 17. If no match is found, use "N/A".
        # 18. This rule applies to all standard fields, not just the examples provided.
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "You are a data mapping specialist. Map extracted headers to standardized payment fields with high accuracy."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=1000
        )
        
        # Parse the response
        llm_output = response.choices[0].message.content
       
        try:
            # Find JSON in the response
            start_idx = llm_output.find('{')
            end_idx = llm_output.rfind('}') + 1
            if start_idx != -1 and end_idx != 0:
                json_str = llm_output[start_idx:end_idx]
                parsed_data = json.loads(json_str)
                return {
                    'status': 'success',
                    'payment_mapping_analysis': parsed_data,
                    'raw_llm_response': llm_output
                }
            else:
                return {
                    'status': 'success',
                    'payment_mapping_analysis': {
                        'header_mapping': {field: 'N/A' for field in standard_fields},
                        'mapping_confidence': {
                            'high_confidence_mappings': [],
                            'medium_confidence_mappings': [],
                            'low_confidence_mappings': standard_fields
                        },
                        'unmapped_headers': extracted_headers,
                        'mapping_summary': llm_output
                    },
                    'raw_llm_response': llm_output
                }
        except json.JSONDecodeError:
            return {
                'status': 'success',
                'payment_mapping_analysis': {
                    'header_mapping': {field: 'N/A' for field in standard_fields},
                    'mapping_confidence': {
                        'high_confidence_mappings': [],
                        'medium_confidence_mappings': [],
                        'low_confidence_mappings': standard_fields
                    },
                    'unmapped_headers': extracted_headers,
                    'mapping_summary': 'JSON parsing failed'
                },
                'raw_llm_response': llm_output
            }
            
    except Exception as e:
        return {
            'status': 'error',
            'error': f'Header mapping failed: {str(e)}',
            'paymentmapping_analysis': {
                'header_mapping': {field: 'N/A' for field in standard_fields},
                'mapping_confidence': {
                    'high_confidence_mappings': [],
                    'medium_confidence_mappings': [],
                    'low_confidence_mappings': standard_fields
                },
                'unmapped_headers': extracted_headers,
                'mapping_summary': 'Mapping failed due to error'
            }
        }

def map_headers_to_standard_invoice_fields(extracted_headers, filename):
    """Map extracted headers to standardized invoice fields"""
    logger.info(f"Starting invoice header mapping for file: {filename}")
    logger.info(f"Extracted headers: {extracted_headers}")
    
    try:
        # Standard invoice field mapping
        standard_fields = [
            "voucherNumber",
            "invoiceId",
            "purchaseOrder",
            "invoiceDate",
            "invoiceDueAmount",
            "grossAmount",
            "discountAmount",
            "netAmount"
        ]
        
        # Create mapping prompt for invoice fields
        prompt = f"""
        Map the following extracted headers from file '{filename}' to the standardized invoice fields.
        
        Extracted Headers: {extracted_headers}
        
        Standard Invoice Fields to map to:
        {standard_fields}
        
        Please provide a JSON response with the following structure:
        {{
            "header_mapping": {{
                "voucherNumber": "mapped_header_or_N/A",
                "invoiceId": "mapped_header_or_N/A",
                "purchaseOrder": "mapped_header_or_N/A",
                "invoiceDate": "mapped_header_or_N/A",
                "invoiceDueAmount": "mapped_header_or_N/A",
                "grossAmount": "mapped_header_or_N/A",
                "discountAmount": "mapped_header_or_N/A",
                "netAmount": "mapped_header_or_N/A"

                
            }},
            "mapping_confidence": {{
                "high_confidence_mappings": ["list_of_fields_with_high_confidence"],
                "medium_confidence_mappings": ["list_of_fields_with_medium_confidence"],
                "low_confidence_mappings": ["list_of_fields_with_low_confidence"]
            }},
            "unmapped_headers": ["list_of_extracted_headers_that_could_not_be_mapped"],
            "mapping_summary": "Brief summary of the mapping process and any issues encountered"
        }}
        
        Invoice Field Mapping Rules:
        1. Map headers based on semantic similarity and common invoice field names
        2. Use "N/A" for fields that cannot be mapped
        3. Map every header, even if the match is weak.
        4. Consider variations in naming:
           - "Invoice #", "Invoice Number", "Inv No" -> "invoiceId"
           - "Voucher #", "Voucher Number", "Voucher" -> "voucherNumber"
           - "PO #", "Purchase Order", "PO Number" -> "purchaseOrder"
           - "Invoice Date", "Date", "Inv Date" -> "invoiceDate"
           - "Due Amount", "Amount Due", "Due" -> "invoiceDueAmount"
           - "Gross Amount", "Total", "Gross" -> "grossAmount"
           - "Discount", "Discount Amount" -> "discountAmount"
           - "Net Amount", "Net Total", "Net" -> "netAmount"
        5. Map date fields to "invoiceDate"
        6. Map amount fields to appropriate amount fields (gross, net, due, discount)
        7. Map voucher/invoice numbers to "voucherNumber" and "invoiceId"
        8. Map purchase order fields to "purchaseOrder"
        9. Use UDF fields for additional data that doesn't fit standard fields
        10. Map Type fields to "recordType"
        11. Use semantic similarity and business context to map fields, not just exact string matches
        11. Consider common synonyms and business terms for invoice fields
        12. Look for partial matches and variations in naming conventions
        """
        
        logger.info(f"Sending invoice mapping prompt to LLM for file: {filename}")
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "You are a data mapping specialist. Map extracted headers to standardized invoice fields with high accuracy. Focus on invoice-specific terminology and business context."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=1000
        )
        
        # Parse the response
        llm_output = response.choices[0].message.content
        logger.info(f"Received LLM invoice mapping response for {filename}")
       
        try:
            # Find JSON in the response
            start_idx = llm_output.find('{')
            end_idx = llm_output.rfind('}') + 1
            if start_idx != -1 and end_idx != 0:
                json_str = llm_output[start_idx:end_idx]
                parsed_data = json.loads(json_str)
                logger.info(f"Successfully parsed invoice mapping data for {filename}")
                return {
                    'status': 'success',
                    'invoice_mapping_analysis': parsed_data,
                    'raw_llm_response': llm_output
                }
            else:
                logger.warning(f"No JSON found in invoice mapping response for {filename}")
                return {
                    'status': 'success',
                    'invoice_mapping_analysis': {
                        'header_mapping': {field: 'N/A' for field in standard_fields},
                        'mapping_confidence': {
                            'high_confidence_mappings': [],
                            'medium_confidence_mappings': [],
                            'low_confidence_mappings': standard_fields
                        },
                        'unmapped_headers': extracted_headers,
                        'mapping_summary': llm_output
                    },
                    'raw_llm_response': llm_output
                }
        except json.JSONDecodeError as e:
            logger.error(f"JSON parsing failed for invoice mapping {filename}: {str(e)}")
            return {
                'status': 'success',
                'invoice_mapping_analysis': {
                    'header_mapping': {field: 'N/A' for field in standard_fields},
                    'mapping_confidence': {
                        'high_confidence_mappings': [],
                        'medium_confidence_mappings': [],
                        'low_confidence_mappings': standard_fields
                    },
                    'unmapped_headers': extracted_headers,
                    'mapping_summary': 'JSON parsing failed'
                },
                'raw_llm_response': llm_output
            }
            
    except Exception as e:
        logger.error(f"Invoice header mapping failed for {filename}: {str(e)}")
        return {
            'status': 'error',
            'error': f'Invoice header mapping failed: {str(e)}',
            'invoice_mapping_analysis': {
                'header_mapping': {field: 'N/A' for field in standard_fields},
                'mapping_confidence': {
                    'high_confidence_mappings': [],
                    'medium_confidence_mappings': [],
                    'low_confidence_mappings': standard_fields
                },
                'unmapped_headers': extracted_headers,
                'mapping_summary': 'Mapping failed due to error'
            }
        }

def map_headers_to_standard_payment_and_invoice_fields(extracted_headers, filename):
    """Map extracted headers to standardized payment and invoice fields"""
    logger.info(f"Starting header mapping for file: {filename}")
    logger.info(f"Extracted headers: {extracted_headers}")
    
    try:
        # Standard field mapping
        standard_fields = [
            "paymentId", 
            "paymentDate",
            "paymentAmount",
            "paymentCurrency",
            "supplierId",
            "supplierAddressName",
            "paymentMemo",
            "voucherNumber",
            "invoiceId",
            "purchaseOrder",
            "invoiceDate",
            "invoiceDueAmount",
            "grossAmount",
            "discountAmount",
            "netAmount"
        ]

        
        # Create mapping prompt for both payment and invoice fields
        prompt = f"""
        Map the following extracted headers from file '{filename}' to the standardized payment and invoice fields.
        
        Extracted Headers: {extracted_headers}
        
        Standard Fields to map to:
        {standard_fields}
        
        Please provide a JSON response with the following structure:
        {{
            "header_mapping": {{
                "paymentId": "actual_header_name_or_N/A", 
                "paymentDate": "actual_header_name_or_N/A",
                "paymentAmount": "actual_header_name_or_N/A",
                "paymentCurrency": "actual_header_name_or_N/A",
                "supplierId": "actual_header_name_or_N/A",
                "supplierAddressName": "actual_header_name_or_N/A",
                "paymentMemo": "actual_header_name_or_N/A",
                "voucherNumber": "actual_header_name_or_N/A",
                "invoiceId": "actual_header_name_or_N/A",
                "purchaseOrder": "actual_header_name_or_N/A",
                "invoiceDate": "actual_header_name_or_N/A",
                "invoiceDueAmount": "actual_header_name_or_N/A",
                "grossAmount": "actual_header_name_or_N/A",
                "discountAmount": "actual_header_name_or_N/A",
                "netAmount": "actual_header_name_or_N/A"
            }},
            "mapping_confidence": {{
                "high_confidence_mappings": ["list_of_fields_with_high_confidence"],
                "medium_confidence_mappings": ["list_of_fields_with_medium_confidence"],
                "low_confidence_mappings": ["list_of_fields_with_low_confidence"]
            }},
            "unmapped_headers": ["list_of_extracted_headers_that_could_not_be_mapped"],
            "mapping_summary": "Brief summary of the mapping process and any issues encountered"
        }}
        
        IMPORTANT MAPPING RULES:
        1. Replace "actual_header_name_or_N/A" with the EXACT header name from the extracted headers list, or "N/A" if no match is found
        2. Map headers based on semantic similarity and common payment/invoice field names
        3. Map every header, even if the match is weak - make your best guess
        4. Do not map multiple standard fields to the same extracted header.
        5. Use "N/A" ONLY for fields that cannot be mapped to any extracted header
        6. Consider these common variations:
           - "Check #", "Check No", "Payment #" -> "paymentId"
           - "Date", "Payment Date", "Transaction Date" -> "paymentDate"
           - "Amount", "Payment Amount", "Gross Amount" -> "paymentAmount"
           - "Currency", "ISOCurr", "Curr" -> "paymentCurrency"
           - "Vendor Name", "Supplier Name", "Paid To" -> "supplierId"
           - "Vendor Address", "Supplier Address" -> "supplierAddressName"
           - "Memo", "Notes", "Description", "Status" -> "paymentMemo"
           - "Invoice #", "Invoice Number", "Inv No" -> "invoiceId"
           - "Voucher #", "Voucher Number", "Voucher" -> "voucherNumber"
           - "PO #", "Purchase Order", "PO Number" -> "purchaseOrder"
           - "Invoice Date", "Inv Date" -> "invoiceDate"
           - "Due Date", "Due Amount", "Amount Due" -> "invoiceDueAmount"
           - "Gross Amount", "Total", "Gross" -> "grossAmount"
           - "Discount", "Discount Amount" -> "discountAmount"
           - "Net Amount", "Net Total", "Net" -> "netAmount"
        
        7. Use semantic similarity and business context to map fields, not just exact string matches
        8. If multiple headers could match, choose the most relevant one
        9. If no suitable header is found, use "N/A"
        
        EXAMPLE:
        If extracted headers are: ["Invoice #", "Date", "Vendor Name", "Amount", "Status"]
        Then mapping should be:
        {{
            "header_mapping": {{
                "paymentId": "N/A",
                "paymentDate": "Date",
                
                "paymentCurrency": "N/A",
                "supplierId": "Vendor Name",
                "supplierAddressName": "N/A",
                "paymentMemo": "Status",
                "voucherNumber": "N/A",
                "invoiceId": "Invoice #",
                "purchaseOrder": "N/A",
                "invoiceDate": "Date",
                "invoiceDueAmount": "N/A",
               
                "discountAmount": "N/A",
                "netAmount": "N/A"
            }}
        }}
    
        """
         # 9. Prefer exact matches, then synonyms, then partial/fuzzy matches.
        # 10. If no suitable header is found, use "N/A".
        # 13. Known synonyms or business terms for the standard field (e.g., for "paymentMemo", also check for "Memo", "Notes", "Description").
        # 14. Partial match (substring, case-insensitive).
        # 15. Semantic similarity (headers with similar meaning in business/finance context).
        # 16. If multiple headers match, select the most relevant one.
        # 17. If no match is found, use "N/A".
        # 18. This rule applies to all standard fields, not just the examples provided.
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "You are a data mapping specialist. Map extracted headers to standardized payment fields with high accuracy."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=1000
        )
        
        # Parse the response
        llm_output = response.choices[0].message.content
       
        try:
            # Find JSON in the response
            start_idx = llm_output.find('{')
            end_idx = llm_output.rfind('}') + 1
            if start_idx != -1 and end_idx != 0:
                json_str = llm_output[start_idx:end_idx]
                parsed_data = json.loads(json_str)
                return {
                    'status': 'success',
                    'payment_mapping_analysis': parsed_data,
                    'raw_llm_response': llm_output
                }
            else:
                return {
                    'status': 'success',
                    'payment_mapping_analysis': {
                        'header_mapping': {field: 'N/A' for field in standard_fields},
                        'mapping_confidence': {
                            'high_confidence_mappings': [],
                            'medium_confidence_mappings': [],
                            'low_confidence_mappings': standard_fields
                        },
                        'unmapped_headers': extracted_headers,
                        'mapping_summary': llm_output
                    },
                    'raw_llm_response': llm_output
                }
        except json.JSONDecodeError:
            return {
                'status': 'success',
                'payment_mapping_analysis': {
                    'header_mapping': {field: 'N/A' for field in standard_fields},
                    'mapping_confidence': {
                        'high_confidence_mappings': [],
                        'medium_confidence_mappings': [],
                        'low_confidence_mappings': standard_fields
                    },
                    'unmapped_headers': extracted_headers,
                    'mapping_summary': 'JSON parsing failed'
                },
                'raw_llm_response': llm_output
            }
            
    except Exception as e:
        return {
            'status': 'error',
            'error': f'Header mapping failed: {str(e)}',
            'paymentmapping_analysis': {
                'header_mapping': {field: 'N/A' for field in standard_fields},
                'mapping_confidence': {
                    'high_confidence_mappings': [],
                    'medium_confidence_mappings': [],
                    'low_confidence_mappings': standard_fields
                },
                'unmapped_headers': extracted_headers,
                'mapping_summary': 'Mapping failed due to error'
            }
        }


def process_file_with_llm(file_path, filename):
    """Process file with LLM to extract structured data"""
    try:
        # Initialize output_file variable
        output_file = None
        
        # Read file content
        file_ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else 'unknown'
        
        if file_ext == 'txt':
            # For text files, read content directly
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Process with LLM
            llm_response = process_text_with_llm(content, filename)
            
        elif file_ext in ['png', 'jpg', 'jpeg', 'gif']:
            # For images, use vision model
            llm_response = process_image_with_llm(file_path, filename)
            
        elif file_ext == 'pdf':
            # For PDFs, extract text first (simplified - you might want to use PyPDF2 or similar)
            llm_response = process_pdf_with_llm(file_path, filename)
            
        else:
            # For other file types, try to extract text or provide basic info
            llm_response = process_other_file_with_llm(file_path, filename)
        
        # Stage 2: If first agent was successful, call mapping agent
        mapping_response = None
        if llm_response.get('status') == 'success' and 'llm_analysis' in llm_response:
            extracted_headers = llm_response['llm_analysis'].get('headers', [])
            if extracted_headers:
                payment_mapping_response = map_headers_to_standard_payment_and_invoice_fields(extracted_headers, filename)
                # invoice_mapping_response = map_headers_to_standard_invoice_fields(extracted_headers, filename)
                if payment_mapping_response.get('status') == 'success' and 'payment_mapping_analysis' in payment_mapping_response:
                    logger.info(f"Payment mapping response: {payment_mapping_response}")
                    payment_mapping_data = payment_mapping_response['payment_mapping_analysis']
                    # if invoice_mapping_response.get('status') == 'success' and 'invoice_mapping_analysis' in invoice_mapping_response:
                    #     logger.info(f"Invoice mapping response: {invoice_mapping_response}")
                    #     invoice_mapping_data = invoice_mapping_response['invoice_mapping_analysis']
                    #     mapping_response = {
                    #         'payment_mapping_analysis': payment_mapping_data,
                    #         'invoice_mapping_analysis': invoice_mapping_data
                    #     }
                    mapping_response = {
                            'payment_mapping_analysis': payment_mapping_data
                        }
                    output_file = generate_output_file(file_path, filename, payment_mapping_data)
                    logger.info(f"Output file: {output_file}")
                    
        
        # Combine both responses
        combined_response = {
            'stage1_extraction': llm_response,
            'stage2_mapping': mapping_response,
            # 'output_file': output_file
        }
        logger.info(f"Combined response: {combined_response}")
        return combined_response
        
    except Exception as e:
        return {
            'error': f'Error processing file with LLM: {str(e)}',
            'status': 'failed'
        }

def process_text_with_llm(content, filename):
    """Process text content with LLM"""
    try:
        prompt = f"""
        Analyze the following content and extract structured data. 
        Identify headers and their corresponding data positions.  Consider that there may be multiple data sets in the file.
        Extract the headers and their positions based on the aligned columns in the file.
        Please extract all columns exactly as they appear in the file, including every numeric column such as Retention, Cash, Discount, Comp., and Tax. Do not skip any columns. Show me both the headers and all data rows.

        
        File: {filename}
        Content:
        {content[:4000]}
        
        Please provide a JSON response with the following structure:
        {{
            "headers": ["header1", "header2", ...],
            "data_positions": [
                {{
                    "header": "header_name",
                    "start_position": number,
                    "end_position": number
                }}
            ],
            "summary": "Brief summary of the content",
            "data_type": "type of data (e.g., table, form, document, etc.)",
            "confidence_score": 0.95
        }}
        
        Focus on identifying:
        1. Column headers or section titles
        2. Data that corresponds to each header
        3. Position information for data extraction
        4. Any structured patterns in the content
        """
        
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "You are a data extraction specialist. Extract structured data from text with precise header and data position information."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=4000
        )
        
        # Parse the response
        llm_output = response.choices[0].message.content
        
        # Try to extract JSON from the response
        try:
            # Find JSON in the response
            start_idx = llm_output.find('{')
            end_idx = llm_output.rfind('}') + 1
            if start_idx != -1 and end_idx != 0:
                json_str = llm_output[start_idx:end_idx]
                parsed_data = json.loads(json_str)
                return {
                    'status': 'success',
                    'llm_analysis': parsed_data,
                    'raw_llm_response': llm_output
                }
            else:
                return {
                    'status': 'success',
                    'llm_analysis': {
                        'headers': [],
                        'data_positions': [],
                        'summary': llm_output,
                        'data_type': 'text',
                        'confidence_score': 0.5
                    },
                    'raw_llm_response': llm_output
                }
        except json.JSONDecodeError:
            return {
                'status': 'success',
                'llm_analysis': {
                    'headers': [],
                    'data_positions': [],
                    'summary': llm_output,
                    'data_type': 'text',
                    'confidence_score': 0.5
                },
                'raw_llm_response': llm_output
            }
            
    except Exception as e:
        return {
            'status': 'error',
            'error': f'LLM processing failed: {str(e)}',
            'llm_analysis': {
                'headers': [],
                'data_positions': [],
                'summary': 'Processing failed',
                'data_type': 'unknown',
                'confidence_score': 0.0
            }
        }

def process_image_with_llm(file_path, filename):
    """Process image with LLM vision model"""
    try:
        # Encode image to base64
        base64_image = encode_file_to_base64(file_path)
        mime_type = get_mime_type(file_path)
        
        prompt = f"""
        Analyze this image and extract structured data. 
        Identify any headers, labels, or column titles and their corresponding data.
        
        File: {filename}
        
        Please provide a JSON response with the following structure:
        {{
            "headers": ["header1", "header2", ...],
            "data_positions": [
                {{
                    "header": "header_name",
                    "position": "top-left, center, etc.",
                    "extracted_data": "actual data found",
                    "coordinates": {{"x": 100, "y": 200}}
                }}
            ],
            "summary": "Brief description of what's in the image",
            "data_type": "type of data (e.g., table, form, chart, etc.)",
            "confidence_score": 0.95
        }}
        
        Focus on:
        1. Text labels and headers visible in the image
        2. Data that corresponds to each header
        3. Spatial positioning of elements
        4. Any structured layouts or tables
        """
        
        response = client.chat.completions.create(
            model="gpt-4-vision-preview",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{mime_type};base64,{base64_image}"
                            }
                        }
                    ]
                }
            ],
            max_tokens=4000
        )
        
        llm_output = response.choices[0].message.content
        
        # Parse the response
        try:
            start_idx = llm_output.find('{')
            end_idx = llm_output.rfind('}') + 1
            if start_idx != -1 and end_idx != 0:
                json_str = llm_output[start_idx:end_idx]
                parsed_data = json.loads(json_str)
                return {
                    'status': 'success',
                    'llm_analysis': parsed_data,
                    'raw_llm_response': llm_output
                }
            else:
                return {
                    'status': 'success',
                    'llm_analysis': {
                        'headers': [],
                        'data_positions': [],
                        'summary': llm_output,
                        'data_type': 'image',
                        'confidence_score': 0.5
                    },
                    'raw_llm_response': llm_output
                }
        except json.JSONDecodeError:
            return {
                'status': 'success',
                'llm_analysis': {
                    'headers': [],
                    'data_positions': [],
                    'summary': llm_output,
                    'data_type': 'image',
                    'confidence_score': 0.5
                },
                'raw_llm_response': llm_output
            }
            
    except Exception as e:
        return {
            'status': 'error',
            'error': f'Image processing failed: {str(e)}',
            'llm_analysis': {
                'headers': [],
                'data_positions': [],
                'summary': 'Image processing failed',
                'data_type': 'image',
                'confidence_score': 0.0
            }
        }

def process_pdf_with_llm(file_path, filename):
    """Process PDF with LLM (simplified - you might want to use PyPDF2)"""
    try:
        # For now, we'll treat PDF as text file
        # In production, you'd want to use PyPDF2 or similar to extract text
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        
        return process_text_with_llm(content, filename)
        
    except Exception as e:
        return {
            'status': 'error',
            'error': f'PDF processing failed: {str(e)}',
            'llm_analysis': {
                'headers': [],
                'data_positions': [],
                'summary': 'PDF processing failed',
                'data_type': 'pdf',
                'confidence_score': 0.0
            }
        }

def process_other_file_with_llm(file_path, filename):
    """Process other file types with LLM"""
    try:
        file_ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else 'unknown'
        
        # Try to read as text
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            return process_text_with_llm(content, filename)
        except:
            # If can't read as text, provide basic file info
            return {
                'status': 'success',
                'llm_analysis': {
                    'headers': ['File Information'],
                    'data_positions': [
                        {
                            'header': 'File Information',
                            'position': 'file_metadata',
                            'extracted_data': f'File type: {file_ext}, Size: {os.path.getsize(file_path)} bytes',
                            'coordinates': {'x': 0, 'y': 0}
                        }
                    ],
                    'summary': f'Binary file of type {file_ext}',
                    'data_type': 'binary',
                    'confidence_score': 0.3
                },
                'raw_llm_response': f'Binary file analysis for {filename}'
            }
            
    except Exception as e:
        return {
            'status': 'error',
            'error': f'File processing failed: {str(e)}',
            'llm_analysis': {
                'headers': [],
                'data_positions': [],
                'summary': 'File processing failed',
                'data_type': 'unknown',
                'confidence_score': 0.0
            }
        }

def process_file_data(file_path, filename):
    """Process file and return structured data"""
    file_stats = os.stat(file_path)
    
    # Get file extension
    file_ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else 'unknown'
    
    # Determine file type category
    file_categories = {
        'txt': 'text',
        'pdf': 'document',
        'doc': 'document',
        'docx': 'document',
        'xls': 'spreadsheet',
        'xlsx': 'spreadsheet',
        'png': 'image',
        'jpg': 'image',
        'jpeg': 'image',
        'gif': 'image',
        'zip': 'archive',
        'rar': 'archive'
    }
    
    file_type = file_categories.get(file_ext, 'unknown')
    
    # Process file content based on type
    content_analysis = {}
    if file_ext == 'txt':
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                content_analysis = {
                    'word_count': len(content.split()),
                    'character_count': len(content),
                    'line_count': len(content.splitlines()),
                    'preview': content[:200] + '...' if len(content) > 200 else content
                }
        except Exception as e:
            content_analysis = {'error': str(e)}
    
    # Process with LLM agent
    llm_analysis = process_file_with_llm(file_path, filename)
    logger.info(f"LLM analysis: {llm_analysis}")
    processed_data = {
        'file_info': {
            'name': filename,
            'original_name': filename,
            'extension': file_ext,
            'type': file_type,
            'size_bytes': file_stats.st_size,
            'size_formatted': format_file_size(file_stats.st_size),
            'upload_timestamp': datetime.now().isoformat(),
            'last_modified': datetime.fromtimestamp(file_stats.st_mtime).isoformat(),
            'file_path': file_path
        },
        'analysis': {
            'file_category': file_type,
            'is_readable': file_ext in ['txt', 'pdf'],
            'is_image': file_ext in ['png', 'jpg', 'jpeg', 'gif'],
            'is_document': file_ext in ['doc', 'docx', 'pdf'],
            'is_archive': file_ext in ['zip', 'rar'],
            'content_analysis': content_analysis
        },
        'llm_agent': llm_analysis,
        'metadata': {
            'upload_id': f"upload_{int(datetime.now().timestamp())}",
            'processing_status': 'completed',
            'processing_time': datetime.now().isoformat()
        }
    }
    
    return processed_data

def generate_output_file(file_path, filename, payment_mapping_analysis):
    """Generate output file based on both payment and invoice mapping analyses"""
    logger.info(f"Starting output file generation for {filename}")
    
    # Read the file content
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    try:
        # Parse both mapping analyses
        if isinstance(payment_mapping_analysis, str):
            payment_mapping_data = json.loads(payment_mapping_analysis)
        else:
            payment_mapping_data = payment_mapping_analysis
            
        # if isinstance(invoice_mapping_analysis, str):
        #     invoice_mapping_data = json.loads(invoice_mapping_analysis)
        # else:
        #     invoice_mapping_data = invoice_mapping_analysis

        # Extract headers from both mapping analyses
        payment_header_mapping = payment_mapping_data.get('header_mapping', {})
        # invoice_header_mapping = invoice_mapping_data.get('header_mapping', {})
        
        logger.info(f"Payment header mapping: {payment_header_mapping}")
        # logger.info(f"Invoice header mapping: {invoice_header_mapping}")
        
        # Combine all headers from both mappings (excluding N/A values)
        combined_headers = {}
        
        # Add payment headers
        for header, mapped_value in payment_header_mapping.items():
            # if mapped_value != 'N/A' and mapped_value:
            combined_headers[header] = mapped_value

        # Add invoice headers (payment headers take precedence if there are conflicts)
        # for header, mapped_value in invoice_header_mapping.items():
        #     if mapped_value != 'N/A' and mapped_value and header not in combined_headers:
        #         combined_headers[header] = mapped_value
        
        logger.info(f"Combined headers: {combined_headers}")
        
        # Create list of target headers
        target_headers = list(combined_headers.keys())
        
        logger.info(f"Target headers for extraction: {target_headers}")

        sample_output_file_path = "templates/output_examples/def_sample_output.csv"
        sample_input_file_path = "templates/input_example/def_input.txt"
        # Read sample files for the prompt
        try:
            with open(sample_input_file_path, 'r', encoding='utf-8') as f:
                sample_input_content = f.read()
        except FileNotFoundError:
            sample_input_content = "Sample input file not found"
            
        try:
            with open(sample_output_file_path, 'r', encoding='utf-8') as f:
                sample_output_content = f.read()
        except FileNotFoundError:
            sample_output_content = "Sample output file not found"

        # Create combined prompt for both payment and invoice data
        prompt = f"""
TASK: Extract structured data from financial content and create CSV with specific column mappings.

File: {filename}
Target Headers: {target_headers}
Header Mapping: {combined_headers}
INPUT CONTENT:
{content[:8000]}

Instructions:
1. Extract EVERY record (row) from the input content. Do NOT skip, filter, or summarize any rows, even if some fields are empty, missing, or N/A.
2. For each row, map the source columns to the target headers using the header mapping. If a value is missing for a header, use N/A.
3. IMPORTANT: If multiple target headers map to the same source header (e.g., both "paymentAmount" and "grossAmount" map to "Gross Amount"), populate BOTH target columns with the SAME value from the source header.
4. CRITICAL: For headers mapped to "N/A" in the mapping, populate those columns with "N/A" in EVERY row.
5. CRITICAL: Each invoice line should be a separate row. If one check has multiple invoices, create a separate row for each invoice with the same check information.
6. The output CSV must have the same number of rows as the input data (excluding headers).
7. Do NOT combine, merge, or summarize any records. Output each row as a separate row in the CSV.
8. The output CSV should have all target headers as columns, in the order provided.
9. Populate the output CSV with the extracted data from the input content.
10. Do not skip populating any field if the header mapping is present for that field.
11. Provide only the CSV content, with no extra text or formatting.
12. EXCLUDE summarization data: Do NOT include rows that contain totals, subtotals, summaries, or aggregated data. Only include individual transaction/record rows.

MAPPING RULES:
- Headers mapped to actual source headers: Extract data from the source header
- Headers mapped to "N/A": Populate with "N/A" in every row
- Multiple headers mapping to same source: Populate all with the same value
- EXCLUDE rows containing: "Total", "Subtotal", "Summary", "Grand Total", "Page Total", "Balance", "Net", "Final", "End of Report", "Page", "of"
- Each invoice line = one row: If a check has multiple invoices, create separate rows for each invoice with the same check information

EXAMPLE:
If mapping shows: {{"paymentId": "Check #", "paymentDate": "Date", "paymentAmount": "Gross Amount", "paymentCurrency": "N/A", "supplierId": "Paid To", "supplierAddressName": "N/A", "paymentMemo": "N/A"}}
Then for each row:
- paymentId column: value from "Check #" column
- paymentDate column: value from "Date" column  
- paymentAmount column: value from "Gross Amount" column
- paymentCurrency column: "N/A"
- supplierId column: value from "Paid To" column
- supplierAddressName column: "N/A"
- paymentMemo column: "N/A"

MULTIPLE INVOICES EXAMPLE:
If one check has multiple invoices:
Check 99467 has invoices 14096 ($11,255.20) and 14097 ($10,350.00)
Create TWO rows:
Row 1: Check 99467, Invoice 14096, Amount $11,255.20
Row 2: Check 99467, Invoice 14097, Amount $10,350.00

EXCLUDE ROWS LIKE:
- "Total Payments: $1,234.56"
- "Page 1 of 3"
- "Grand Total: $5,678.90"
- "Summary Report"
- "End of Report"
- "--------" (dashed lines)
- "=======" (equals lines)

Expected Output Format:
{','.join(target_headers)}
[extracted data rows with values separated by commas]
"""
        
        logger.info(f"Sending combined prompt to LLM for file {filename}")
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a data extraction specialist. Extract structured data from text that may contain both payment and invoice information, and output as CSV format with precise headers."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=4000
        )
        
        llm_output = response.choices[0].message.content
        logger.info(f"Received LLM response for {filename}")
        
        # Generate output file path
        base_name = os.path.splitext(os.path.basename(file_path))[0]
        output_file_path = f"{base_name}_mapped_stg1.csv"
        
        # Write the CSV content to file
        with open(output_file_path, 'w', encoding='utf-8') as f:
            f.write(llm_output)
        
        logger.info(f"Successfully generated combined output file: {output_file_path}")
        
        # Return comprehensive result with both mappings
        return {
            'output_file_path': output_file_path,
            'combined_headers': combined_headers,
            'target_headers': target_headers,
            'payment_mapping_analysis': payment_mapping_data,
            # 'payment_header_mapping': payment_header_mapping
        }

    except Exception as e:
        logger.error(f"Error generating output file for {filename}: {str(e)}")
        return None
        

def generate_output_file1(file_path, filename, payment_mapping_analysis):
    """Generate output file based on both payment and invoice mapping analyses"""
    logger.info(f"Starting output file generation for {filename}")
    
    # Read the file content
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    try:
        # Parse both mapping analyses
        if isinstance(payment_mapping_analysis, str):
            payment_mapping_data = json.loads(payment_mapping_analysis)
        else:
            payment_mapping_data = payment_mapping_analysis
            
        # if isinstance(invoice_mapping_analysis, str):
        #     invoice_mapping_data = json.loads(invoice_mapping_analysis)
        # else:
        #     invoice_mapping_data = invoice_mapping_analysis

        # Extract headers from both mapping analyses
        payment_header_mapping = payment_mapping_data.get('header_mapping', {})
        # invoice_header_mapping = invoice_mapping_data.get('header_mapping', {})
        
        logger.info(f"Payment header mapping: {payment_header_mapping}")
        # logger.info(f"Invoice header mapping: {invoice_header_mapping}")
        
        # Combine all headers from both mappings (excluding N/A values)
        combined_headers = {}
        
        # Add payment headers
        for header, mapped_value in payment_header_mapping.items():
            # if mapped_value != 'N/A' and mapped_value:
            combined_headers[header] = mapped_value

        # Add invoice headers (payment headers take precedence if there are conflicts)
        # for header, mapped_value in invoice_header_mapping.items():
        #     if mapped_value != 'N/A' and mapped_value and header not in combined_headers:
        #         combined_headers[header] = mapped_value
        
        logger.info(f"Combined headers: {combined_headers}")
        
        # Create list of target headers
        target_headers = list(combined_headers.keys())
        
        logger.info(f"Target headers for extraction: {target_headers}")

        sample_output_file_path = "templates/output_examples/def_sample_output.csv"
        sample_input_file_path = "templates/input_example/def_input.txt"
        # Read sample files for the prompt
        try:
            with open(sample_input_file_path, 'r', encoding='utf-8') as f:
                sample_input_content = f.read()
        except FileNotFoundError:
            sample_input_content = "Sample input file not found"
            
        try:
            with open(sample_output_file_path, 'r', encoding='utf-8') as f:
                sample_output_content = f.read()
        except FileNotFoundError:
            sample_output_content = "Sample output file not found"

        # Create combined prompt for both payment and invoice data
        prompt = f"""
IMPORTANT: The output CSV must include every row from the input data. Do not skip or filter out any records for any reason.

Analyze the following content and extract structured data that may contain both payment and invoice information. 
Consider that there may be multiple data sets in the file.
Extract the data from the file for the specified headers and create a CSV output file.

File: {filename}
Target Headers: {target_headers}
Combined Header Mapping: {combined_headers}

Content:
{content[:10000]}

Instructions:
1. Extract EVERY record (row) from the input content. Do NOT skip, filter, or summarize any rows, even if some fields are empty, missing, or N/A.
2. For each row, map the source columns to the target headers using the combined header mapping. If a value is missing for a header, use N/A.
3. IMPORTANT: If multiple target headers map to the same source header (e.g., both "paymentAmount" and "grossAmount" map to "Gross Amount"), populate BOTH target columns with the SAME value from the source header.
4. CRITICAL: For headers mapped to "N/A" in the mapping, populate those columns with "N/A" in EVERY row.
5. CRITICAL: Each invoice line should be a separate row. If one check has multiple invoices, create a separate row for each invoice with the same check information.
6. The output CSV must have the same number of rows as the input data (excluding headers).
7. Do NOT combine, merge, or summarize any records. Output each row as a separate row in the CSV.
8. The output CSV should have all target headers as columns, in the order provided.
9. Populate the output CSV with the extracted data from the input content.
10. Do not skip populating any field if the header mapping is present for that field.
11. Provide only the CSV content, with no extra text or formatting.
12. EXCLUDE summarization data: Do NOT include rows that contain totals, subtotals, summaries, or aggregated data. Only include individual transaction/record rows.

MAPPING RULES:
- Headers mapped to actual source headers: Extract data from the source header
- Headers mapped to "N/A": Populate with "N/A" in every row
- Multiple headers mapping to same source: Populate all with the same value
- EXCLUDE rows containing: "Total", "Subtotal", "Summary", "Grand Total", "Page Total", "Balance", "Net", "Final", "End of Report", "Page", "of"
- Each invoice line = one row: If a check has multiple invoices, create separate rows for each invoice with the same check information

EXAMPLE:
If mapping shows: {{"paymentId": "Check #", "paymentDate": "Date", "paymentAmount": "Gross Amount", "paymentCurrency": "N/A", "supplierId": "Paid To", "supplierAddressName": "N/A", "paymentMemo": "N/A"}}
Then for each row:
- paymentId column: value from "Check #" column
- paymentDate column: value from "Date" column  
- paymentAmount column: value from "Gross Amount" column
- paymentCurrency column: "N/A"
- supplierId column: value from "Paid To" column
- supplierAddressName column: "N/A"
- paymentMemo column: "N/A"

MULTIPLE INVOICES EXAMPLE:
If one check has multiple invoices:
Check 99467 has invoices 14096 ($11,255.20) and 14097 ($10,350.00)
Create TWO rows:
Row 1: Check 99467, Invoice 14096, Amount $11,255.20
Row 2: Check 99467, Invoice 14097, Amount $10,350.00

EXCLUDE ROWS LIKE:
- "Total Payments: $1,234.56"
- "Page 1 of 3"
- "Grand Total: $5,678.90"
- "Summary Report"
- "End of Report"
- "--------" (dashed lines)
- "=======" (equals lines)

Expected Output Format:
{','.join(target_headers)}
[extracted data rows with values separated by commas]
"""
        
        logger.info(f"Sending combined prompt to LLM for file {filename}")
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a data extraction specialist. Extract structured data from text that may contain both payment and invoice information, and output as CSV format with precise headers."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=4000
        )
        
        llm_output = response.choices[0].message.content
        logger.info(f"Received LLM response for {filename}")
        
        # Generate output file path
        base_name = os.path.splitext(os.path.basename(file_path))[0]
        output_file_path = f"{base_name}_mapped_stg2.csv"
        
        # Write the CSV content to file
        with open(output_file_path, 'w', encoding='utf-8') as f:
            f.write(llm_output)
        
        logger.info(f"Successfully generated combined output file: {output_file_path}")
        
        # Return comprehensive result with both mappings
        return {
            'output_file_path': output_file_path,
            'combined_headers': combined_headers,
            'target_headers': target_headers,
            'payment_mapping_analysis': payment_mapping_data,
            # 'payment_header_mapping': payment_header_mapping
        }

    except Exception as e:
        logger.error(f"Error generating output file for {filename}: {str(e)}")
        return None
        

def format_file_size(size_bytes):
    """Format file size in human readable format"""
    if size_bytes == 0:
        return "0 Bytes"
    size_names = ["Bytes", "KB", "MB", "GB"]
    i = 0
    while size_bytes >= 1024 and i < len(size_names) - 1:
        size_bytes /= 1024.0
        i += 1
    return f"{size_bytes:.2f} {size_names[i]}"
