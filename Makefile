.PHONY: test demo grafico serve assets check clean

test:
	python3 -m unittest discover -s tests -v

demo:
	./bin/ara642 demo

grafico:
	./bin/ara642 grafico assets/grafico.svg

serve:
	./bin/ara642 serve

assets:
	python3 tools/make_assets.py

check: test
	./bin/ara642 grafico /tmp/grafico-642.svg
	diff assets/grafico.svg /tmp/grafico-642.svg

clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
