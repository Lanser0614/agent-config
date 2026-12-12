SHELL := /bin/bash
SCRIPTS := ./scripts
.DEFAULT_GOAL := help
.PHONY: help install doctor update uninstall validate init-project test test-full

help: ## Show available commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  make %-14s %s\n", $$1, $$2}'
	@echo "  Options: DRY_RUN=1 (install/update/uninstall/init-project), RUNTIME=1 (doctor), PROJECT=/path"

install: ## Link global instructions and skills (INDEXER=1 adds Tree-sitter)
	@$(SCRIPTS)/install.sh $(if $(DRY_RUN),--dry-run)

doctor: ## Diagnose configuration (RUNTIME=1 adds local agent introspection)
	@$(SCRIPTS)/doctor.sh $(if $(RUNTIME),--runtime)

update: ## Reconcile links, refresh managed copies, run doctor
	@$(SCRIPTS)/update.sh $(if $(DRY_RUN),--dry-run)

uninstall: ## Remove only resources managed by agent-config
	@$(SCRIPTS)/uninstall.sh $(if $(DRY_RUN),--dry-run)

validate: ## Validate repo: files, script syntax, skills, Makefile
	@$(SCRIPTS)/doctor.sh --repo-only

init-project: ## Create missing AGENTS.md/CLAUDE.md: make init-project PROJECT=/path
	@test -n "$(PROJECT)" || { echo "usage: make init-project PROJECT=/path/to/project"; exit 2; }
	@$(SCRIPTS)/init-project.sh $(if $(DRY_RUN),--dry-run) "$(PROJECT)"

test: ## Run isolated harness, indexer and non-paid eval tests
	@$(SCRIPTS)/smoke-test.sh
	@python3 -B -m unittest discover -s skills/parallel-development/tests -v
	@python3 -B -m unittest discover -s tests -v
	@python3 -B -m unittest discover -s skills/codebase-indexer/tests -v
	@python3 -B -m unittest discover -s evals/tests -v

test-full: ## Run indexer fixtures and require every supported parser
	@interpreter="$$(./scripts/indexer-python.sh)" || exit 1; \
	  AGENT_INDEX_PYTHON="$$interpreter" AGENT_INDEX_REQUIRE_PARSERS=1 python3 -B -m unittest discover -s skills/codebase-indexer/tests -v

.PHONY: context-install context-doctor context-update context-uninstall
context-install: ## Register optional Context Mode MCP (CONTEXT_AGENTS=codex,claude,opencode)
context-doctor: ## Check managed registrations and MCP tools
context-update: ## Reconcile managed clients with pinned package and current Node
context-uninstall: ## Disconnect managed Context Mode entries, preserving local data
context-install context-doctor context-update context-uninstall:
	@python3 -B $(SCRIPTS)/context-mode.py $(@:context-%=%) $(if $(filter 1,$(DRY_RUN)),--dry-run)
