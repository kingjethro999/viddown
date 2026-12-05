.PHONY: test check install-hooks demo clean
test:
	python3 -m unittest discover -s tests -v
check: test
	python3 -m compileall -q viddown scripts tests
	python3 scripts/bump_version.py --check
install-hooks:
	./scripts/install-hooks.sh
demo:
	python3 -m viddown --list-formats https://example.com/
clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
