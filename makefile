SRC ?= $(HOME)/OldPCFiles/puck

.PHONY: html import clean serve

# Build the site in docs/ from the edited chapter files in text/.
html:
	python3 bin/build.py

# One-off: re-extract text/ from the original Word files (overwrites edits!).
import:
	python3 bin/import.py --src "$(SRC)"

serve: html
	python3 -m http.server -d docs 8000

clean:
	rm -rf docs
