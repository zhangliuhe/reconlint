.PHONY: setup test coverage demo lint pages docker-build docker-demo ci clean

setup:
	uv venv
	uv pip install --python .venv/bin/python -e ".[dev]"

test:
	.venv/bin/pytest

coverage:
	.venv/bin/pytest --cov=reconlint --cov-report=term-missing

ci:
	bash scripts/ci.sh

lint:
	.venv/bin/ruff check .

demo:
	.venv/bin/reconlint demo --out-dir demo_out

pages:
	.venv/bin/reconlint demo --out-dir docs/demo
	@echo "已生成 docs/demo/report.html"

docker-build:
	docker build -t reconlint:dev .

docker-demo:
	docker run --rm -v "$(PWD)/demo_out:/data" reconlint:dev demo --out-dir /data

clean:
	rm -rf demo_out .pytest_cache .ruff_cache build dist *.egg-info
