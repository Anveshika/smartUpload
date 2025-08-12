# Data Mapping Agent

A powerful AI-powered data transformation agent that takes data files and header mapping details as input and creates output files with specified columns using LLM (Large Language Model) technology.

## Features

- **AI-Powered Column Mapping**: Automatically maps input columns to desired output columns using GPT-4
- **Multiple File Formats**: Supports CSV, Excel, JSON, and text files
- **Custom Mapping**: Option to provide custom column mappings
- **Data Transformations**: Supports various transformation types (direct, concat, split, format, calculate)
- **Confidence Scoring**: Provides confidence levels for each mapping
- **Batch Processing**: Process multiple files at once
- **Web Interface**: Beautiful, modern web UI for easy interaction
- **CLI Interface**: Command-line interface for automation and scripting

## Installation

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Set OpenAI API Key**:
   ```bash
   export OPENAI_API_KEY="your-openai-api-key-here"
   ```

## Usage

### Web Interface

1. **Start the Flask application**:
   ```bash
   python app.py
   ```

2. **Access the web interface**:
   - Open your browser and go to `http://localhost:5000/data-mapping`
   - Upload your data file
   - Specify desired output columns
   - Optionally provide custom mapping
   - Click "Transform Data" to process

### Command Line Interface

#### Basic Usage
```bash
python cli_mapping_agent.py input.csv "col1,col2,col3"
```

#### Advanced Usage
```bash
# Specify output file
python cli_mapping_agent.py input.csv "col1,col2,col3" -o output.csv

# Use custom mapping
python cli_mapping_agent.py input.csv "col1,col2,col3" -m '{"col1": "input_col1", "col2": "input_col2"}'

# Use mapping from JSON file
python cli_mapping_agent.py input.csv "col1,col2,col3" -m mapping.json

# Batch process multiple files
python cli_mapping_agent.py "file1.csv,file2.csv" "col1,col2,col3" --batch

# Verbose output
python cli_mapping_agent.py input.csv "col1,col2,col3" -v
```

### Programmatic Usage

```python
from src.data_mapping_agent import DataMappingAgent

# Initialize agent
agent = DataMappingAgent()

# Process a file with automatic mapping
result = agent.process_file(
    input_file_path="input.csv",
    output_columns=["Transaction_ID", "Date", "Amount"]
)

# Process with custom mapping
custom_mapping = {
    "Transaction_ID": "Check R",
    "Date": "Date",
    "Amount": "Gross Amount"
}

result = agent.process_file(
    input_file_path="input.csv",
    output_columns=["Transaction_ID", "Date", "Amount"],
    custom_mapping=custom_mapping
)

print(result)
```

## File Format Support

### Input Formats
- **CSV**: Comma-separated values
- **Excel**: .xlsx and .xls files
- **JSON**: JSON data files
- **Text**: Fixed-width or delimited text files

### Output Format
- **CSV**: All output is generated as CSV files

## Mapping Types

The agent supports several types of data transformations:

1. **Direct**: Simple column copy
2. **Concat**: Combine multiple columns
3. **Split**: Extract parts of a column
4. **Format**: Date/number formatting
5. **Calculate**: Mathematical operations

## Example

### Input File (def_input_full.csv)
```csv
Check R,Date,Period,Paid To,Voucher,Invoice,Gross Amount,Retention,Cash,Discount
33428,1/18/2023,May 2023,AAAAAA Concrete Cutting,140522,54098,375.00,0.00,-375.00,0.00
```

### Desired Output Columns
```
Transaction_ID,Transaction_Date,Period,Vendor_Name,Amount
```

### Generated Mapping
```json
{
  "mapping": {
    "Transaction_ID": "Check R",
    "Transaction_Date": "Date",
    "Period": "Period",
    "Vendor_Name": "Paid To",
    "Amount": "Gross Amount"
  },
  "confidence": {
    "high_confidence_mappings": ["Transaction_ID", "Transaction_Date", "Period", "Vendor_Name", "Amount"],
    "medium_confidence_mappings": [],
    "low_confidence_mappings": []
  }
}
```

### Output File
```csv
Transaction_ID,Transaction_Date,Period,Vendor_Name,Amount
33428,1/18/2023,May 2023,AAAAAA Concrete Cutting,375.00
```

## API Endpoints

### POST /api/map-data
Transform a data file using AI-powered mapping.

**Request**:
- `file`: Uploaded data file
- `output_columns`: Comma-separated list of desired output columns
- `custom_mapping` (optional): JSON string with custom mapping

**Response**:
```json
{
  "success": true,
  "input_file": "input.csv",
  "output_file": "input_mapped.csv",
  "input_headers": ["Check R", "Date", "Period", ...],
  "output_columns": ["Transaction_ID", "Transaction_Date", ...],
  "mapping": {"Transaction_ID": "Check R", ...},
  "transformations": {},
  "confidence": {"high_confidence_mappings": [...], ...},
  "rows_processed": 20,
  "rows_output": 20
}
```

### POST /api/test-mapping
Test the mapping functionality with the sample file.

## Configuration

### Environment Variables
- `OPENAI_API_KEY`: Your OpenAI API key (required)

### Custom Mapping Format
```json
{
  "output_column_name": "input_column_name",
  "another_output_col": "another_input_col"
}
```

## Error Handling

The agent includes comprehensive error handling:

- **File Format Errors**: Unsupported file formats
- **Mapping Errors**: Invalid custom mappings
- **API Errors**: OpenAI API issues
- **Data Errors**: Malformed or corrupted data

## Performance

- **Small Files** (< 1MB): Processing time ~2-5 seconds
- **Medium Files** (1-10MB): Processing time ~5-15 seconds
- **Large Files** (> 10MB): Processing time ~15+ seconds

Performance depends on:
- File size and complexity
- Number of columns
- OpenAI API response time
- Network latency

## Troubleshooting

### Common Issues

1. **"OpenAI API key is required"**
   - Set the `OPENAI_API_KEY` environment variable
   - Or pass the API key directly to the agent constructor

2. **"File type not supported"**
   - Ensure your file is in a supported format (CSV, Excel, JSON, TXT)
   - Check file extension and content

3. **"No valid output columns provided"**
   - Provide at least one output column name
   - Use comma-separated format: "col1,col2,col3"

4. **"Invalid custom mapping JSON format"**
   - Ensure your JSON is properly formatted
   - Use double quotes for strings
   - Example: `{"output_col": "input_col"}`

### Debug Mode

Enable verbose logging:
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For support and questions:
- Create an issue in the repository
- Check the troubleshooting section
- Review the example files in the repository 