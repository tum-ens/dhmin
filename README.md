# dhmin

> **Template Notice**: This is a template README for infDB tools. Replace all placeholders in [brackets] with your tool-specific information.

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Usage](#usage)
- [Output](#output)
- [Troubleshooting](#troubleshooting)
- [License and Citation](#license-and-citation)
- [Contact](#contact)

## Overview

  * dhmin is a mixed integer linear programming model for single-commodity energy infrastructure networks systems with a focus on high spatial resolution.
  * It finds the minimum cost/maximum revenue tradeoff for the size of this network.
  * Time is represented by a (small) set of weighted time steps that represent peak (short duration) or typical (long duration) loads, allowing to basically provide a discretized annual load duration curve.
  * Spatial data is prepared using package *Geopandas*, which supports a wide range of storage formats. By default, ESRI shapefiles are used for storing the street network and edges, together with all location dependent parameters (length and peak demand for edges, capacity and costs for vertices). The other technical and cost parameters are provided as a plain `dict`.

**Use Cases:**
- [Use case 1]
- [Use case 2]
- [Use case 3]

## Features

- [Feature 1 - brief description]
- [Feature 2 - brief description]
- [Feature 3 - brief description]
- [Feature 4 - brief description]

## Prerequisites

Before using this tool, ensure you have:

- infDB instance running (see [infDB documentation](https://infdb.readthedocs.io/))
- Docker and Docker Compose installed
- solver installed (e.g., GLPK, CBC, CPLEX, Gurobi) and accessible to Pyomo

## Installation

### Clone the Repository

If this tool is part of the infDB repository:
```bash
# Already included in infDB under tools/dhmin/
cd infdb/tools/dhmin
```

If this is a standalone tool:
```bash
git clone [repository-url] dhmin
cd dhmin
```

## Configuration

### Configuration File

The tool is configured via `configs/config-dhmin.yml`. Copy the template first:

```bash
cp configs/config-dhmin.yml.template configs/config-dhmin.yml
```

### Configuration Options

Edit `configs/config-dhmin.yml` with your settings:

```yaml
dhmin:
  name: [instance-name]
  config-infdb: "config-infdb.yml"
  path:
    base: "data"
    output: "{dhmin/path/base}/{dhmin/name}"
  logging:
    path: "{dhmin/path/base}/dhmin.log"
    level: "INFO"  # ERROR, WARNING, INFO, DEBUG
  
  # Tool-specific settings
  [setting1]:
    status: active
    [parameter1]: [value1]
    [parameter2]: [value2]
  
  [setting2]:
    [parameter1]: [value1]
```

**Configuration Parameters:**

| Parameter | Description | Default | Required |
|-----------|-------------|---------|----------|
| `name` | Instance name | - | Yes |
| `config-infdb` | Path to infDB config | `config-infdb.yml` | Yes |
| `path/base` | Base data directory | `data` | Yes |
| `logging/level` | Log verbosity | `INFO` | No |
| [Add tool-specific parameters] | | | |

### Environment Variables

If needed, configure environment variables in `.env`:

```bash
CONFIG_INFDB_PATH=../infdb/configs  # Path to infDB config folder
[TOOL]_DATA_PATH=./data             # Path to data folder
```

## Usage

### Run the Tool

Execute the tool using Docker Compose:

```bash
docker compose -f tools/dhmin/compose.yml up
```

For standalone execution:
```bash
docker compose up
```

### Command-Line Options

[If applicable, describe any command-line arguments or options]

```bash
# Example with options
docker compose -f tools/dhmin/compose.yml up --build
```

### Execution Modes

[Describe different ways the tool can be run, if applicable]

- **Standard Mode**: [Description]
- **[Alternative Mode]**: [Description]

## Output

### Output Location

Results are stored in:
```
data/[instance-name]/
├── [output-file-1]
├── [output-folder]/
│   ├── [file-1]
│   └── [file-2]
└── logs/
  └── dhmin.log
```

### Output Format

[Describe the format and structure of output files]

- **[Output Type 1]**: [Description and format]
- **[Output Type 2]**: [Description and format]

### Database Integration

[If the tool writes to infDB, describe which tables/schemas are affected]

Data is written to the following database tables:
- `[schema].[table1]`: [Description]
- `[schema].[table2]`: [Description]

## Troubleshooting

### Common Issues

**Issue**: [Common problem description]
```
Error message example
```
**Solution**: [How to fix it]

---

**Issue**: [Another common problem]
**Solution**: [How to fix it]

### Logging

Check logs for detailed error information:
```bash
# View container logs
docker compose logs dhmin

# View application log file
cat data/[instance-name]/logs/dhmin.log
```

### Getting Help

If you encounter issues:
1. Check the logs for error messages
2. Verify configuration settings
3. Ensure infDB is running and accessible
4. Review the [troubleshooting section in infDB docs](https://infdb.readthedocs.io/)
5. Open an issue on the repository

## License and Citation

This tool is licensed under the **MIT License** (MIT).  
See [LICENSE](LICENSE) for rights and obligations.  
See the *Cite this repository* function or [CITATION.cff](CITATION.cff) for citation.

Copyright (C) 2013-2016  Johannes Dorfner

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <http://www.gnu.org/licenses/>

## Contact

Patrick Buchenberg

Chair of Renewable and Sustainable Energy System
Technical University of Munich (TUM) 
Email: patrick.buchenberg@tum.de
[https://www.epe.ed.tum.de/ens/staff/ensteam/patrick-buchenberg/](https://www.epe.ed.tum.de/ens/staff/ensteam/patrick-buchenberg/)

---

**Part of the InfDB ecosystem**: [https://infdb.readthedocs.io/](https://infdb.readthedocs.io/)
