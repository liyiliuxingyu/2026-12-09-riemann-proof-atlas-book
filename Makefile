# Build the book PDF. Requires XeLaTeX and the fonts listed in README.md.
MAIN = riemann-proof-atlas
.PHONY: all pdf clean tex
all: pdf
pdf: tex
	cd book && xelatex -interaction=nonstopmode $(MAIN).tex > /dev/null 2>&1 || true
	cd book && xelatex -interaction=nonstopmode $(MAIN).tex > /dev/null 2>&1 || true
	cd book && xelatex -interaction=nonstopmode $(MAIN).tex
	@echo 'book/$(MAIN).pdf'
tex:
	python3 scripts/build_book.py
clean:
	rm -f book/*.aux book/*.toc book/*.out book/*.log
