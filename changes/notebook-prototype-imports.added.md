Add `setup_notebook(prototype_modules=("visualization",))` to import helpers from
`<project>/prototypes/visualization` after finding the project root. Dotted names
select nested folders. Missing or escaping folders fail before import paths change.
