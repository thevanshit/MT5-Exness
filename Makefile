.PHONY: all build dev run clean test lint frontend frontend-deps

all: build

frontend-deps:
	cd ../frontend && npm install

frontend: frontend-deps
	cd ../frontend && npm run dev

backend-dev:
	cd ../backend && go run cmd/serve/main.go

dev: frontend-deps
	cd ../frontend && npm run dev &
	sleep 3
	cd ../backend && go run cmd/serve/main.go

build:
	cd ../frontend && npm run build
	cd ../backend && go build -o ../exness-terminal ./cmd/serve

run: build
	cd .. && ./exness-terminal

clean:
	rm -f ../exness-terminal
	cd ../frontend && rm -rf dist

test:
	cd ../backend && go test ./...

lint:
	cd ../backend && go vet ./...

.DEFAULT_GOAL := build