from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory, jsonify
import os
import json
import logging
from werkzeug.utils import secure_filename
from datetime import datetime

# Import agent methods from src/agents.py
import sys
sys.path.append('src')
from agents import (
    process_file_data,
    allowed_file
)

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('app.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = 'your-secret-key-here'  # Change this to a secure secret key

# Configuration
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'doc', 'docx', 'xls', 'xlsx', 'zip', 'rar', 'csv'}

# Create uploads directory if it doesn't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size



@app.route('/')
def index():
    return render_template('index.html')



@app.route('/upload', methods=['POST'])
def upload_file():
    logger.info("Received file upload request")
    
    if 'file' not in request.files:
        logger.error("No file in request")
        return jsonify({'error': 'No file selected'}), 400
    
    file = request.files['file']
    
    if file.filename == '':
        logger.error("Empty filename")
        return jsonify({'error': 'No file selected'}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(file_path)
        logger.info(f"File saved to: {file_path}")
        
        # Process the uploaded file using agents
        processed_data = process_file_data(file_path, filename)
        
        return jsonify({
            'success': True,
            'message': f'File "{filename}" processed successfully by LLM agent!',
            'data': processed_data
        })
    else:
        logger.error(f"File type not allowed: {file.filename}")
        return jsonify({'error': 'File type not allowed. Please upload a valid file.'}), 400



@app.route('/download/<filename>')
def download_file(filename):
    """Download a file from the uploads directory."""
    try:
        logger.info(f"Download request for file: {filename}")
        return send_from_directory(app.config['UPLOAD_FOLDER'], filename, as_attachment=True)
    except Exception as e:
        logger.error(f"Download failed for {filename}: {e}")
        return jsonify({'error': f'File not found: {str(e)}'}), 404


@app.route('/generate_output', methods=['POST'])
def generate_output():
    """Generate output file using the provided mapping data."""
    logger.info("Received generate output request")
    
    try:
        # Get JSON data from request
        data = request.get_json()
        
        if not data:
            logger.error("No JSON data in request")
            return jsonify({'error': 'No data provided'}), 400
        
        # Extract required fields
        file_path = data.get('file_path')
        filename = data.get('filename')
        payment_mapping_analysis = data.get('payment_mapping_analysis')
        # invoice_mapping_analysis = data.get('invoice_mapping_analysis')
        
        if not all([file_path, filename, payment_mapping_analysis]):
            logger.error("Missing required fields in request")
            return jsonify({'error': 'Missing required fields: file_path, filename, payment_mapping_analysis'}), 400
        
        # Import generate_output_file function
        from agents import generate_output_file1
        
        # Generate output file
        logger.info(f"Generating output file for {filename}")
        result = generate_output_file1(file_path, filename, payment_mapping_analysis)
        
        if result and result.get('output_file_path'):
            logger.info(f"Output file generated successfully: {result['output_file_path']}")
            return jsonify({
                'success': True,
                'message': 'Output file generated successfully!',
                # 'output_file_path': result['output_file_path'],
                # 'combined_headers': result.get('combined_headers', {}),
                # 'target_headers': result.get('target_headers', [])
            })
        else:
            logger.error("Failed to generate output file")
            return jsonify({'error': 'Failed to generate output file'}), 500
            
    except Exception as e:
        logger.error(f"Error generating output file: {e}", exc_info=True)
        return jsonify({'error': f'Error generating output file: {str(e)}'}), 500


    """Debug endpoint to test mapping with detailed logging."""
    logger.info("Received debug mapping request")
    
    if not data_mapping_agent:
        logger.error("Data mapping agent not available for debug")
        return jsonify({'error': 'Data mapping agent not available'}), 500
    
    try:
        # Test with the sample file
        test_file = "def_input_full.csv"
        if not os.path.exists(test_file):
            logger.error(f"Test file not found: {test_file}")
            return jsonify({'error': 'Test file not found'}), 404
        
        logger.info(f"Debug: Reading test file: {test_file}")
        
        # Test reading the file
        try:
            df = data_mapping_agent.read_data_file(test_file)
            logger.info(f"Debug: File read successfully. Shape: {df.shape}")
            logger.info(f"Debug: Columns: {list(df.columns)}")
            logger.info(f"Debug: First few rows: {df.head(2).to_dict('records')}")
        except Exception as e:
            logger.error(f"Debug: Error reading file: {e}")
            return jsonify({'error': f'Error reading file: {str(e)}'}), 500
        
        output_columns = [
            "Transaction_ID",
            "Transaction_Date", 
            "Period",
            "Vendor_Name",
            "Amount"
        ]
        
        logger.info(f"Debug: Output columns: {output_columns}")
        
        # Test mapping generation
        try:
            input_headers = list(df.columns)
            logger.info(f"Debug: Input headers: {input_headers}")
            
            mapping_result = data_mapping_agent.generate_mapping(input_headers, output_columns)
            logger.info(f"Debug: Generated mapping: {mapping_result}")
            
            return jsonify({
                'success': True,
                'debug_info': {
                    'input_headers': input_headers,
                    'output_columns': output_columns,
                    'mapping_result': mapping_result,
                    'file_shape': df.shape,
                    'sample_data': df.head(2).to_dict('records')
                }
            })
            
        except Exception as e:
            logger.error(f"Debug: Error generating mapping: {e}", exc_info=True)
            return jsonify({'error': f'Error generating mapping: {str(e)}'}), 500
        
    except Exception as e:
        logger.error(f"Error in debug mapping: {e}", exc_info=True)
        return jsonify({'error': f'Error in debug mapping: {str(e)}'}), 500


if __name__ == '__main__':
    logger.info("Starting Flask application")
    app.run(debug=True)
