# Usage:
#   python src/extract.py <path/to/file.pdf>
# Example:
#   python src/extract.py data/reduced/en/ball.pdf
import argparse
import json
import time
from pathlib import Path
from llama_cloud import LlamaCloud
from schema import FinancialFields
from dotenv import load_dotenv
import os

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

parser = argparse.ArgumentParser(description="Extract financial fields from a PDF.")
parser.add_argument("pdf", type=Path, help="PDF file path (e.g. data/reduced/en/ball.pdf)")
args = parser.parse_args()

in_path = args.pdf.expanduser().resolve()
if not in_path.is_file():
    parser.error(f"File not found: {in_path}")

client = LlamaCloud(api_key=os.environ["LLAMA_CLOUD_API_KEY"])

out_path = ROOT / "data" / "extractions" / f"{in_path.stem}.json"

data_schema = FinancialFields.model_json_schema()

# Upload
file_obj = client.files.create(file=in_path, purpose="extract")

# Submit an extract job
job = client.extract.create(
    file_input=file_obj.id,
    configuration={
        "data_schema": data_schema,
        "parse_tier": "cost_effective", # or 'agentic' (x3 credits)
        "tier": "cost_effective",        # or 'agentic' (x3 credits)
        "extraction_target": "per_doc",
        "cite_sources": True,
        "confidence_scores": True
    },
)

# Poll until the job reaches a terminal state
while job.status not in ("COMPLETED", "FAILED", "CANCELLED"):
    time.sleep(2)
    job = client.extract.get(job.id)

if job.status != "COMPLETED":
    raise RuntimeError(f"Extract job {job.id} ended in {job.status}: {job.error_message}")

# Fetch the result again, with citations and confidence scores
job = client.extract.get(job.id, expand=["extract_metadata"])
fields = job.extract_metadata.field_metadata.document_metadata

# Save the values and the metadata to separate files
out_path.parent.mkdir(parents=True, exist_ok=True)
# Match the ground-truth layout: company_id / language first, then the extracted data
result = {
    "company_id": in_path.stem,
    "language": in_path.parent.name,
    **job.extract_result,
}
out_path.write_text(
    json.dumps(result, indent=4, ensure_ascii=False),
    encoding="utf-8",
)

meta_path = out_path.with_name(f"{in_path.stem}.metadata.json")
meta_path.write_text(
    json.dumps(fields, indent=4, ensure_ascii=False, default=str),
    encoding="utf-8",
)

print(f"Extraction saved to {out_path}")
print(f"Metadata saved to {meta_path}")