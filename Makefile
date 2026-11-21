.PHONY: setup test demo lint docker-build docker-demo clean

setup:
	uv venv
	uv pip install --python .venv/bin/python -e ".[dev]"

test:
	.venv/bin/pytest

lint:
	.venv/bin/ruff check .

demo:
	.venv/bin/recon-qa demo --out-dir demo_out

docker-build:
	docker build -t recon-qa:dev .

docker-demo:
	docker run --rm -v "$(PWD)/demo_out:/data" recon-qa:dev demo --out-dir /data

clean:
	rm -rf demo_out .pytest_cache .ruff_cache build dist *.egg-info
