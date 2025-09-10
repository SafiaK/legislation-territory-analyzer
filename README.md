# Territorial Disambiguation Research Project

A comprehensive pipeline for analyzing territorial extent information in UK legislation, comparing AKN XML tags with Explanatory Notes Annex data using multiple techniques including NER and LLM-based approaches.

## Overview

This project implements pipelines using multiple techniques to find the territory of each section for the Education Act 2005 and match it with the annex. The system processes legislation XML files, extracts territorial information, and uses both Named Entity Recognition (NER) and Large Language Model (LLM) approaches to assign territories to sections.

## Features

- **XML Processing**: Downloads and parses Education Act 2005 XML files
- **Annex Processing**: Downloads and parses explanatory notes annex data
- **NER-based Assignment**: Uses spaCy for geographical entity recognition
- **LLM-based Assignment**: Uses Ollama with deepseek-r1 model for intelligent territorial assignment
- **Comprehensive Evaluation**: Measures accuracy against ground truth data
- **Smart Assignment**: Combines multiple techniques for optimal results

## Project Structure

```
Jurix-TerritorialDisambigution/
├── Data/                           # Raw data files
│   ├── 2005/18/                   # Education Act 2005 sections and schedules
│   └── data.xml                   # Main legislation XML
├── Result/                        # Output results and reports
├── LegislationHandler.py          # Downloads and parses UK legislation XML
├── territorial_input_generator.py # XML parsing and data preparation
├── annex_to_llm_input_generator_complete.py # Annex data processing for evaluation
├── ner_territorial_assigner.py    # NER-based territorial assignment
├── llm_territorial_assigner.py    # LLM-based territorial assignment
├── smart_territorial_assigner.py  # Combined approach
├── territorial_evaluation_comprehensive.py # Accuracy evaluation
├── compare_territories.py         # Territory comparison utilities
├── experiments.ipynb              # Jupyter notebook for experiments
└── requirements.txt               # Python dependencies
```

## Installation

### Prerequisites

1. **Python 3.8+**
2. **Ollama** - Required for LLM functionality

### Install Ollama

```bash
# macOS (using Homebrew)
brew install ollama

# Or download from https://ollama.ai/
```

### Install Ollama Models

```bash
# Install the required model
ollama pull deepseek-r1:8b
```

### Python Dependencies

```bash
# Install Python packages
pip install -r requirements.txt

# Or install manually
pip install requests pandas spacy

# Download spaCy English model
python -m spacy download en_core_web_sm
```

## Usage

### 1. Download Data Sources

First, download the required data sources:

**Download Education Act 2005 XML and parse it:**
```bash
python LegislationHandler.py
```

**Download Annex data (explanatory notes):**
```bash
python experiments.ipynb
```

### 2. Data Preparation

Generate input files for the territorial assignment pipeline:

**Generate territorial input from XML:**
```bash
python territorial_input_generator.py
```

**Generate annex input for evaluation:**
```bash
python annex_to_llm_input_generator_complete.py
```

This creates:
- `territorial_llm_input_hierarchical.json` - Processed hierarchical data from XML (used as input for NER/LLM assigners)
- `territorial_sections_for_llm_education_complete.json` - Annex data for evaluation (ground truth)

### 3. NER-based Assignment

Run NER territorial assignment using the hierarchical input:

```bash
python ner_territorial_assigner.py
```

**Input**: `territorial_llm_input_hierarchical.json`  
**Output**: `ner_territorial_assignment_report.json`

This uses spaCy NER to detect geographical entities and assign territories.

### 4. LLM-based Assignment

Run LLM territorial assignment using the hierarchical input:

```bash
python llm_territorial_assigner.py
```

**Input**: `territorial_llm_input_hierarchical.json`  
**Output**: `territorial_assignments_*.json`

This uses Ollama with deepseek-r1:8b model for intelligent territorial assignment.


### 5. Evaluation

Evaluate the accuracy of assignments against ground truth:

```bash
python territorial_evaluation_comprehensive.py
```


## Output Files

- `territorial_llm_input_hierarchical.json` - Processed hierarchical data - Original Baseline assignments 
- `ner_territorial_assignment_report.json` - NER-based assignments
- `territorial_assignments_*.json` - LLM-based assignments
- `smart_territorial_assignment_report.json` - Combined approach results



## License

This project is for research purposes. Please ensure compliance with relevant data usage policies when working with legislative documents.

## Contact

For questions or issues, please open an issue in the repository or contact the project maintainers.