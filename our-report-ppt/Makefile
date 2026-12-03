REPORT=report

.PHONY: pdf clean

pdf:
	latexmk -pdf -interaction=nonstopmode -halt-on-error $(REPORT).tex

clean:
	latexmk -C $(REPORT).tex
