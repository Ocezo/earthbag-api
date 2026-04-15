# Earthbag API

Simple Flask API used to analyze two images through an external binary and expose the generated result files.

## Overview

The API provides two main routes:

- `POST /analyze`: uploads two images, runs the analysis, and returns scores plus result URLs
- `GET /results/<job_id>/<filename>`: serves generated files for a given job

## Requirements

- Python 3
- Flask
- Werkzeug
- Analysis binary available at:
  - `/opt/earthbag/bin/image_analyzer`
- Writable directories:
  - `/opt/earthbag/uploads`
  - `/opt/earthbag/results`

## Installation

Install the minimal Python dependencies:

```bash
pip install flask werkzeug
```

## Run The API

From the project directory:

```bash
python app.py
```

Default address:

```text
http://0.0.0.0:5000
```

## `POST /analyze`

### Expected fields

Send a `multipart/form-data` request with:

- `token`: API token
- `image1`: first image
- `image2`: second image

### Supported extensions

- `jpg`
- `jpeg`
- `png`
- `webp`

### `curl` example

```bash
curl -X POST http://localhost:5000/analyze \
  -F "token=earthbag_8f4a2d9c_long_secret_2026" \
  -F "image1=@image1.jpg" \
  -F "image2=@image2.jpg"
```

### Success response

Example JSON response:

```json
{
  "ok": true,
  "job_id": "job_123456abcdef",
  "stdout": "...",
  "stderr": "",
  "result_urls": {
    "aligned": "/results/job_123456abcdef/aligned_image1_to_image2.jpg",
    "mask": "/results/job_123456abcdef/derivation_change_mask.png",
    "overlay": "/results/job_123456abcdef/derivation_overlay.jpg"
  },
  "context_score": 0.91,
  "derivation_score": 0.48,
  "ai_image1_score": 0.12,
  "ai_image2_score": 0.27
}
```

### Possible status codes

- `200`: analysis completed successfully
- `400`: missing fields, empty filename, or unsupported extension
- `403`: invalid token
- `500`: internal error or analysis binary failure
- `504`: analysis timeout after 120 seconds

## `GET /results/<job_id>/<filename>`

Used to retrieve a generated file for a given job.

Example:

```bash
curl http://localhost:5000/results/job_123456abcdef/derivation_overlay.jpg --output overlay.jpg
```

## Expected Server Layout

```text
/opt/earthbag/
├── bin/
│   └── image_analyzer
├── uploads/
└── results/
```

## Notes

- Each request creates a unique job ID in the format `job_<id>`
- Uploaded files are stored in `/opt/earthbag/uploads/<job_id>`
- Result files are stored in `/opt/earthbag/results/<job_id>`
- In case of timeout or early failure, temporary folders are removed
