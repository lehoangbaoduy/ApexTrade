.PHONY: up down test migrate logs

up:
	docker compose -f deploy/docker-compose.yml up -d

down:
	docker compose -f deploy/docker-compose.yml down

logs:
	docker compose -f deploy/docker-compose.yml logs -f

test:
	pytest

migrate:
	cd backend && alembic upgrade head
