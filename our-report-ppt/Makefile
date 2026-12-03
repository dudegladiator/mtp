REPORT=report
SLIDES=slides

.PHONY: all pdf slides clean

all: pdf slides

pdf:
	latexmk -pdf -interaction=nonstopmode -halt-on-error $(REPORT).tex

slides:
	latexmk -pdf -interaction=nonstopmode -halt-on-error $(SLIDES).tex

clean:
	latexmk -c $(REPORT).tex
	latexmk -c $(SLIDES).tex
