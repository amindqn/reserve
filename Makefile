SOURCES = $(wildcard apps/backend/*.salam apps/frontend/*.salam)
.PHONY: build dev lint format test setup seed
build: build/server
build/server: $(SOURCES) salam.toml
	mkdir -p build
	salam build $(SOURCES) -o $@
dev: build
	./build/server
lint:
	salam check $(SOURCES)
format:
	salam format -r apps
test: build
	python3 -m unittest discover -s tests -v
