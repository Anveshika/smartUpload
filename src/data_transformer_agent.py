import os
import re
import csv
import json
import pandas as pd
from typing import Dict, List, Tuple, Optional, Any
import xml.etree.ElementTree as ET
from datetime import datetime

class DataTransformerAgent:
    """
    Agent that transforms input data files based on header mapping specifications
    """
    
    def __init__(self):
        self.standard_fields = [
            'recordType', 'paymentId', 'paymentDate', 'paymentAmount', 
            'paymentCurrency', 'supplierId', 'supplierAddressName',
            'udf1', 'udf2', 'udf3', 'udf4', 'udf5', 'udf6', 'udf7', 'udf8', 'udf9', 'udf10',
            'paymentMemo'
        ]
    
    def parse_input_file(self, input_file_path: str, config_file_path: Optional[str] = None) -> List[Dict]:
        """
        Parse input file based on configuration or auto-detect format
        """
        try:
            file_ext = input_file_path.split('.')[-1].lower()
            
            if file_ext == 'csv':
                return self._parse_csv_file(input_file_path)
            elif file_ext == 'txt':
                return self._parse_text_file(input_file_path, config_file_path)
            elif file_ext in ['xlsx', 'xls']:
                return self._parse_excel_file(input_file_path)
            else:
                return self._parse_generic_file(input_file_path)
                
        except Exception as e:
            print(f"Error parsing input file: {e}")
            return []
    
    def _parse_csv_file(self, file_path: str) -> List[Dict]:
        """Parse CSV file"""
        data = []
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    data.append(dict(row))
        except Exception as e:
            print(f"Error parsing CSV: {e}")
        return data
    
    def _parse_excel_file(self, file_path: str) -> List[Dict]:
        """Parse Excel file"""
        try:
            df = pd.read_excel(file_path)
            return df.to_dict('records')
        except Exception as e:
            print(f"Error parsing Excel: {e}")
            return []
    
    def _parse_text_file(self, file_path: str, config_file_path: Optional[str] = None) -> List[Dict]:
        """Parse text file using configuration or auto-detect"""
        if config_file_path and os.path.exists(config_file_path):
            return self._parse_with_config(file_path, config_file_path)
        else:
            return self._parse_fixed_width_auto(file_path)
    
    def _parse_with_config(self, file_path: str, config_file_path: str) -> List[Dict]:
        """Parse using XML configuration"""
        try:
            tree = ET.parse(config_file_path)
            root = tree.getroot()
            
            # Extract configuration
            file_type = root.find('FileType').text if root.find('FileType') is not None else 'FixedWidthTable'
            header_pattern = root.find('HeaderLinePattern').text if root.find('HeaderLinePattern') is not None else None
            skip_patterns = [p.text for p in root.findall('SkipPatterns/Pattern')] if root.find('SkipPatterns') is not None else []
            voided_pattern = root.find('VoidedPattern').text if root.find('VoidedPattern') is not None else None
            sub_row_pattern = root.find('SubRowPattern').text if root.find('SubRowPattern') is not None else None
            
            # Get column definitions
            columns = []
            for col in root.findall('ColumnDefinitions/Column'):
                name = col.get('name')
                start = int(col.get('start', 0))
                end = col.get('end')
                end = int(end) if end and end != '' else None
                columns.append({'name': name, 'start': start, 'end': end})
            
            return self._parse_fixed_width_with_config(file_path, columns, skip_patterns, voided_pattern, sub_row_pattern)
            
        except Exception as e:
            print(f"Error parsing with config: {e}")
            return self._parse_fixed_width_auto(file_path)
    
    def _parse_fixed_width_with_config(self, file_path: str, columns: List[Dict], 
                                     skip_patterns: List[str], voided_pattern: str, 
                                     sub_row_pattern: str) -> List[Dict]:
        """Parse fixed-width file with configuration"""
        data = []
        current_main_row = None
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            for line in lines:
                line = line.rstrip('\n')
                
                # Skip empty lines and separator lines
                if not line.strip() or any(re.match(pattern, line.strip()) for pattern in skip_patterns):
                    continue
                
                # Check if it's a sub-row (continuation line)
                if sub_row_pattern and re.match(sub_row_pattern, line):
                    if current_main_row:
                        # Extract sub-row data and merge with main row
                        sub_row_data = self._extract_sub_row_data(line, columns)
                        if sub_row_data:
                            # Create new row with main row data + sub row data
                            new_row = current_main_row.copy()
                            new_row.update(sub_row_data)
                            data.append(new_row)
                    continue
                
                # Check if line contains voided pattern
                if voided_pattern and voided_pattern in line:
                    # Handle voided entries
                    row_data = self._extract_row_data(line, columns)
                    if row_data:
                        row_data['recordType'] = 'VOIDED'
                        data.append(row_data)
                    continue
                
                # Regular data row
                row_data = self._extract_row_data(line, columns)
                if row_data:
                    current_main_row = row_data
                    data.append(row_data)
            
        except Exception as e:
            print(f"Error parsing fixed-width with config: {e}")
        
        return data
    
    def _extract_row_data(self, line: str, columns: List[Dict]) -> Optional[Dict]:
        """Extract data from a line based on column definitions"""
        row_data = {}
        
        for col in columns:
            start = col['start']
            end = col['end']
            
            if end is None:
                # Column extends to end of line
                value = line[start:].strip()
            else:
                value = line[start:end].strip()
            
            row_data[col['name']] = value
        
        return row_data if any(row_data.values()) else None
    
    def _extract_sub_row_data(self, line: str, columns: List[Dict]) -> Optional[Dict]:
        """Extract data from sub-row line"""
        # For sub-rows, we typically only have some columns filled
        # Find which columns have data in this sub-row
        sub_row_data = {}
        
        for col in columns:
            start = col['start']
            end = col['end']
            
            if end is None:
                value = line[start:].strip()
            else:
                value = line[start:end].strip()
            
            if value:  # Only include non-empty values
                sub_row_data[col['name']] = value
        
        return sub_row_data if sub_row_data else None
    
    def _parse_fixed_width_auto(self, file_path: str) -> List[Dict]:
        """Auto-detect and parse fixed-width file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            # Find header line
            header_line = None
            for line in lines[:20]:  # Check first 20 lines
                if 'Check R' in line and 'Date' in line and 'Paid To' in line:
                    header_line = line
                    break
            
            if not header_line:
                return []
            
            # Auto-detect column positions
            columns = self._auto_detect_columns(header_line)
            
            # Parse data
            data = []
            for line in lines:
                if line.strip() and not line.startswith('-') and 'Check R' not in line:
                    row_data = self._extract_row_data(line, columns)
                    if row_data:
                        data.append(row_data)
            
            return data
            
        except Exception as e:
            print(f"Error auto-parsing fixed-width: {e}")
            return []
    
    def _auto_detect_columns(self, header_line: str) -> List[Dict]:
        """Auto-detect column positions from header line"""
        columns = []
        
        # Define expected column names and their approximate positions
        expected_columns = [
            ('Check R', 0, 10),
            ('Date', 10, 20),
            ('Period', 20, 30),
            ('Paid To', 30, 70),
            ('Voucher', 70, 80),
            ('Invoice', 80, 90),
            ('Gross Amount', 90, 110),
            ('Retention', 110, 120),
            ('Cash', 120, 130),
            ('Discount', 130, 140),
            ('Workers Comp.', 140, 150),
            ('State Tax', 150, 160)
        ]
        
        for name, start, end in expected_columns:
            # Check if this column name appears in the header
            if name in header_line:
                columns.append({'name': name, 'start': start, 'end': end})
        
        return columns
    
    def _parse_generic_file(self, file_path: str) -> List[Dict]:
        """Parse generic file format"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Try to detect format and parse accordingly
            lines = content.splitlines()
            
            # Check if it's tab-separated
            if '\t' in lines[0]:
                return self._parse_tsv_content(content)
            
            # Check if it's comma-separated
            elif ',' in lines[0] and len(lines[0].split(',')) > 2:
                return self._parse_csv_content(content)
            
            # Default to space-separated
            else:
                return self._parse_space_separated_content(content)
                
        except Exception as e:
            print(f"Error parsing generic file: {e}")
            return []
    
    def _parse_tsv_content(self, content: str) -> List[Dict]:
        """Parse tab-separated content"""
        lines = content.splitlines()
        if not lines:
            return []
        
        headers = lines[0].split('\t')
        data = []
        
        for line in lines[1:]:
            if line.strip():
                values = line.split('\t')
                row = {}
                for i, value in enumerate(values):
                    if i < len(headers):
                        row[headers[i]] = value.strip()
                data.append(row)
        
        return data
    
    def _parse_csv_content(self, content: str) -> List[Dict]:
        """Parse CSV content"""
        lines = content.splitlines()
        if not lines:
            return []
        
        headers = [h.strip() for h in lines[0].split(',')]
        data = []
        
        for line in lines[1:]:
            if line.strip():
                values = [v.strip() for v in line.split(',')]
                row = {}
                for i, value in enumerate(values):
                    if i < len(headers):
                        row[headers[i]] = value
                data.append(row)
        
        return data
    
    def _parse_space_separated_content(self, content: str) -> List[Dict]:
        """Parse space-separated content"""
        lines = content.splitlines()
        if not lines:
            return []
        
        # Find the line with the most fields (likely the header)
        max_fields = 0
        header_line = None
        
        for line in lines[:10]:
            fields = line.split()
            if len(fields) > max_fields:
                max_fields = len(fields)
                header_line = line
        
        if not header_line:
            return []
        
        headers = header_line.split()
        data = []
        
        for line in lines:
            if line.strip() and line != header_line:
                values = line.split()
                row = {}
                for i, value in enumerate(values):
                    if i < len(headers):
                        row[headers[i]] = value
                data.append(row)
        
        return data
    
    def transform_data(self, input_data: List[Dict], header_mapping: Dict[str, str]) -> List[Dict]:
        """
        Transform input data according to header mapping
        """
        transformed_data = []
        
        for row in input_data:
            transformed_row = {}
            
            # Map each standard field
            for standard_field in self.standard_fields:
                mapped_header = header_mapping.get(standard_field)
                
                if mapped_header and mapped_header in row:
                    # Direct mapping
                    transformed_row[standard_field] = row[mapped_header]
                elif standard_field in row:
                    # Field already exists with standard name
                    transformed_row[standard_field] = row[standard_field]
                else:
                    # Set default value
                    transformed_row[standard_field] = self._get_default_value(standard_field)
            
            transformed_data.append(transformed_row)
        
        return transformed_data
    
    def _get_default_value(self, field_name: str) -> Any:
        """Get default value for a standard field"""
        defaults = {
            'recordType': 'PAYMENT',
            'paymentId': '',
            'paymentDate': '',
            'paymentAmount': '0.00',
            'paymentCurrency': 'USD',
            'supplierId': '',
            'supplierAddressName': '',
            'paymentMemo': '',
        }
        
        if field_name.startswith('udf'):
            return ''
        
        return defaults.get(field_name, '')
    
    def save_transformed_data(self, data: List[Dict], output_path: str, format: str = 'csv') -> bool:
        """
        Save transformed data to file
        """
        try:
            if format.lower() == 'csv':
                if data:
                    with open(output_path, 'w', newline='', encoding='utf-8') as f:
                        writer = csv.DictWriter(f, fieldnames=self.standard_fields)
                        writer.writeheader()
                        writer.writerows(data)
                return True
            
            elif format.lower() == 'json':
                with open(output_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2)
                return True
            
            elif format.lower() == 'excel':
                df = pd.DataFrame(data)
                df.to_excel(output_path, index=False)
                return True
            
            else:
                print(f"Unsupported format: {format}")
                return False
                
        except Exception as e:
            print(f"Error saving transformed data: {e}")
            return False
    
    def process_file(self, input_file_path: str, header_mapping: Dict[str, str], 
                    output_file_path: str, config_file_path: Optional[str] = None,
                    output_format: str = 'csv') -> Dict:
        """
        Main function to process input file and create transformed output
        """
        result = {
            'status': 'success',
            'input_file': input_file_path,
            'output_file': output_file_path,
            'records_processed': 0,
            'records_transformed': 0,
            'message': ''
        }
        
        try:
            # Parse input file
            input_data = self.parse_input_file(input_file_path, config_file_path)
            result['records_processed'] = len(input_data)
            
            if not input_data:
                result['status'] = 'error'
                result['message'] = 'No data found in input file'
                return result
            
            # Transform data
            transformed_data = self.transform_data(input_data, header_mapping)
            result['records_transformed'] = len(transformed_data)
            
            # Save transformed data
            if self.save_transformed_data(transformed_data, output_file_path, output_format):
                result['message'] = f"Successfully transformed {len(transformed_data)} records to {output_file_path}"
            else:
                result['status'] = 'error'
                result['message'] = 'Failed to save transformed data'
            
        except Exception as e:
            result['status'] = 'error'
            result['message'] = str(e)
        
        return result

# Convenience functions for easy usage
def transform_file(input_file_path: str, header_mapping: Dict[str, str], 
                  output_file_path: str, config_file_path: Optional[str] = None,
                  output_format: str = 'csv') -> Dict:
    """
    Convenience function to transform a file
    """
    agent = DataTransformerAgent()
    return agent.process_file(input_file_path, header_mapping, output_file_path, config_file_path, output_format)

def example_usage():
    """
    Example usage of the data transformer agent
    """
    # Example header mapping
    header_mapping = {
        'recordType': 'Type',
        'paymentId': 'Trans #',
        'paymentDate': 'Date',
        'paymentAmount': 'Paid Amount',
        'paymentCurrency': 'Currency',
        'supplierId': 'Supplier ID',
        'supplierAddressName': 'Name',
        'paymentMemo': 'Memo',
        'udf1': 'Due Date',
        'udf2': 'Original Amount'
    }
    
    # Transform a file
    result = transform_file(
        input_file_path='dummy_transactions.txt',
        header_mapping=header_mapping,
        output_file_path='transformed_transactions.csv',
        output_format='csv'
    )
    
    print("Transformation Result:")
    print(f"Status: {result['status']}")
    print(f"Message: {result['message']}")
    print(f"Records processed: {result['records_processed']}")
    print(f"Records transformed: {result['records_transformed']}")

if __name__ == "__main__":
    example_usage() 