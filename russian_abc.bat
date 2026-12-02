@rem Build Russian ABC deck (pass --refresh to regenerate cached mnemonics via API)
python -m russian_abc build-deck --age 6 --gender girl --generate-missing -y -o russian_abc.apkg
