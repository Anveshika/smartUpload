import os
import re
import xml.etree.ElementTree as ET
from xml.dom import minidom
import openai
from typing import Dict, List, Tuple, Optional

# OpenAI Configuration
client = openai.OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

def analyze_file_structure(file_path: str) -> Dict:
    """
    Analyze the structure of an input file to understand its format
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
            lines = content.splitlines()
        
        analysis = {
            'total_lines': len(lines),
            'non_empty_lines': len([l for l in lines if l.strip()]),
            'max_line_length': max(len(l) for l in lines) if lines else 0,
            'sample_lines': lines[:10],  # First 10 lines
            'line_patterns': [],
            'potential_headers': [],
            'separators': [],
            'fixed_width_indicators': []
        }
        
        # Analyze line patterns
        for line in lines[:20]:  # Analyze first 20 lines
            if line.strip():
                analysis['line_patterns'].append({
                    'line': line,
                    'length': len(line),
                    'has_numbers': bool(re.search(r'\d', line)),
                    'has_currency': bool(re.search(r'[\$,\d+\.\d+]', line)),
                    'has_dates': bool(re.search(r'\d{1,2}[/-]\d{1,2}[/-]\d{2,4}', line)),
                    'leading_spaces': len(line) - len(line.lstrip())
                })
        
        # Detect potential headers (lines with mixed case, no numbers, shorter length)
        for line in lines[:10]:
            if line.strip() and not re.search(r'\d', line) and len(line.strip()) < 100:
                analysis['potential_headers'].append(line.strip())
        
        # Detect separators (lines with dashes, underscores, etc.)
        for line in lines:
            if re.match(r'^[-=_*]+$', line.strip()):
                analysis['separators'].append(line)
        
        # Detect fixed-width indicators (consistent spacing patterns)
        if len(lines) > 1:
            first_line = lines[0]
            second_line = lines[1] if len(lines) > 1 else ""
            
            # Check for consistent column positions
            spaces = []
            current_pos = 0
            for i, char in enumerate(first_line):
                if char == ' ':
                    if current_pos == 0:
                        current_pos = i
                else:
                    if current_pos > 0:
                        spaces.append((current_pos, i))
                        current_pos = 0
            
            if spaces:
                analysis['fixed_width_indicators'] = spaces
        
        return analysis
        
    except Exception as e:
        return {'error': str(e)}

def generate_xml_config_prompt(input_file_path: str, example_config_path: Optional[str] = None) -> str:
    """
    Generate a prompt for the LLM to create XML configuration
    """
    file_analysis = analyze_file_structure(input_file_path)
    
    # Read the input file content
    with open(input_file_path, 'r', encoding='utf-8') as f:
        input_content = f.read()
    
    prompt = f"""
You are an expert at creating XML configuration files for parsing structured text files. 
Your task is to analyze an input file and generate an appropriate XML configuration that defines how to parse it.

INPUT FILE ANALYSIS:
- Total lines: {file_analysis.get('total_lines', 0)}
- Non-empty lines: {file_analysis.get('non_empty_lines', 0)}
- Max line length: {file_analysis.get('max_line_length', 0)}
- File path: {input_file_path}

SAMPLE LINES FROM INPUT FILE:
"""
    
    for i, line in enumerate(file_analysis.get('sample_lines', [])[:5]):
        prompt += f"{i+1}: {repr(line)}\n"
    
    prompt += f"""

LINE PATTERN ANALYSIS:
"""
    
    for pattern in file_analysis.get('line_patterns', [])[:3]:
        prompt += f"- Line length: {pattern['length']}, Has numbers: {pattern['has_numbers']}, Has currency: {pattern['has_currency']}, Has dates: {pattern['has_dates']}, Leading spaces: {pattern['leading_spaces']}\n"
    
    if file_analysis.get('potential_headers'):
        prompt += f"\nPOTENTIAL HEADERS DETECTED:\n"
        for header in file_analysis['potential_headers']:
            prompt += f"- {header}\n"
    
    if file_analysis.get('separators'):
        prompt += f"\nSEPARATOR LINES DETECTED:\n"
        for sep in file_analysis['separators'][:3]:
            prompt += f"- {repr(sep)}\n"
    
    if file_analysis.get('fixed_width_indicators'):
        prompt += f"\nFIXED-WIDTH COLUMN INDICATORS:\n"
        for start, end in file_analysis['fixed_width_indicators']:
            prompt += f"- Column position: {start}-{end}\n"
    
    if example_config_path and os.path.exists(example_config_path):
        with open(example_config_path, 'r', encoding='utf-8') as f:
            example_config = f.read()
        prompt += f"""

EXAMPLE CONFIGURATION FILE ({example_config_path}):
```xml
{example_config}
```

Use this example as a reference for the structure and format of your XML configuration.
"""
    
    prompt += f"""

TASK:
Based on the analysis above, generate an XML configuration file that can be used to parse the input file. 
The configuration should include:

1. FileType: Determine if it's FixedWidthTable, DelimitedTable, or MixedFormat
2. HeaderLinePattern: Regex pattern to identify header lines
3. ColumnDefinitions: Define column positions and names for fixed-width files, or delimiter info for CSV-like files
4. SkipPatterns: Patterns for lines that should be skipped (separators, empty lines, etc.)
5. SpecialPatterns: Handle special cases like VOIDED entries, totals, etc.
6. Encoding: Usually utf-8
7. SubRowPattern: Pattern to identify continuation/sub-rows
8. Any other relevant parsing rules

Generate ONLY the XML configuration, no explanations or additional text.
"""
    
    return prompt

def generate_xml_config(input_file_path: str, example_config_path: Optional[str] = None) -> str:
    """
    Generate XML configuration for parsing an input file using LLM
    """
    try:
        prompt = generate_xml_config_prompt(input_file_path, example_config_path)
        
        response = client.chat.completions.create(
            model="gpt-4",
            messages=[
                {"role": "system", "content": "You are an expert XML configuration generator for file parsing. Generate clean, well-structured XML configurations based on file analysis."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=2000
        )
        
        xml_config = response.choices[0].message.content.strip()
        
        # Clean up the response - remove any markdown formatting
        if xml_config.startswith('```xml'):
            xml_config = xml_config[6:]
        if xml_config.endswith('```'):
            xml_config = xml_config[:-3]
        
        xml_config = xml_config.strip()
        
        # Validate XML structure
        try:
            ET.fromstring(xml_config)
            return xml_config
        except ET.ParseError as e:
            # Try to fix common XML issues
            xml_config = fix_xml_structure(xml_config)
            return xml_config
            
    except Exception as e:
        return f"<Error>Failed to generate XML config: {str(e)}</Error>"

def fix_xml_structure(xml_string: str) -> str:
    """
    Fix common XML structure issues
    """
    # Remove any non-XML content before the first <
    start_idx = xml_string.find('<')
    if start_idx > 0:
        xml_string = xml_string[start_idx:]
    
    # Ensure proper closing tags
    if not xml_string.endswith('>'):
        xml_string += '>'
    
    # Try to parse and pretty print
    try:
        root = ET.fromstring(xml_string)
        return minidom.parseString(ET.tostring(root)).toprettyxml(indent="  ")
    except:
        return xml_string

def save_xml_config(xml_config: str, output_path: str) -> bool:
    """
    Save XML configuration to file
    """
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(xml_config)
        return True
    except Exception as e:
        print(f"Error saving XML config: {e}")
        return False

def generate_config_for_file(input_file_path: str, output_config_path: str, example_config_path: Optional[str] = None) -> Dict:
    """
    Main function to generate XML configuration for an input file
    """
    result = {
        'status': 'success',
        'input_file': input_file_path,
        'output_config': output_config_path,
        'xml_config': '',
        'analysis': {}
    }
    
    try:
        # Analyze the input file
        result['analysis'] = analyze_file_structure(input_file_path)
        
        # Generate XML configuration
        xml_config = generate_xml_config(input_file_path, example_config_path)
        result['xml_config'] = xml_config
        
        # Save the configuration
        if save_xml_config(xml_config, output_config_path):
            result['message'] = f"XML configuration generated and saved to {output_config_path}"
        else:
            result['status'] = 'error'
            result['message'] = "Failed to save XML configuration"
            
    except Exception as e:
        result['status'] = 'error'
        result['message'] = str(e)
    
    return result

# Example usage function
def example_usage():
    """
    Example of how to use the config generator agent
    """
    # Example 1: Generate config for def_input.txt using existing config as example
    result1 = generate_config_for_file(
        input_file_path='uploads/def_input.txt',
        output_config_path='generated_config.xml',
        example_config_path='def_input_parse_config.xml'
    )
    
    print("Config Generation Result:")
    print(f"Status: {result1['status']}")
    print(f"Message: {result1.get('message', '')}")
    
    if result1['status'] == 'success':
        print(f"\nGenerated XML Config:\n{result1['xml_config']}")

if __name__ == "__main__":
    example_usage() 