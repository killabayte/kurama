FAMILY ?= ..

.PHONY: install uninstall test test-family test-callers publish-site
install:
	@python3 install.py

uninstall:
	@python3 install.py --uninstall

test:
	@TEST_FAMILY= python3 -m unittest discover -s tests -v

test-family:
	@TEST_FAMILY="$(abspath $(FAMILY))" python3 -m unittest discover -s tests -v

test-callers: test-family

# Publish just the committed static files; concurrent updates fail a normal fast-forward push.
publish-site:
	@set -eu; \
	tree=$$(git rev-parse HEAD:site); \
	if git fetch --quiet origin refs/heads/gh-pages 2>/dev/null; then \
	  parent=$$(git rev-parse FETCH_HEAD); \
	  if test "$$tree" = "$$(git rev-parse "$$parent^{tree}")"; then echo "Site is already published."; exit 0; fi; \
	  commit=$$(git commit-tree "$$tree" -p "$$parent" -m "Publish field guide from $$(git rev-parse --short HEAD)"); \
	else \
	  commit=$$(git commit-tree "$$tree" -m "Publish field guide from $$(git rev-parse --short HEAD)"); \
	fi; \
	git push origin "$$commit:refs/heads/gh-pages"
