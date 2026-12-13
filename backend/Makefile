# Se corre dentro de Docker porque GeoDjango necesita GDAL (dificil de instalar en Windows).
dev:
	docker compose up --build web
test:
	docker compose run --rm web pytest -q
lint:
	docker compose run --rm web sh -c "ruff check . && ruff format --check ."
shell:
	docker compose run --rm web python manage.py shell
