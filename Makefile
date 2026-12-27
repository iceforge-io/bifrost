.PHONY: install test lint
install:
	python -m pip install -e '.[dev]'
test:
	python -m unittest discover -s tests -v
lint:
	ruff check src tests scripts
