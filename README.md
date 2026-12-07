# pdf_publication

Module G of the modular DITA documentation system (configuration
protocol, section 7 G). Publishes content from A (with or without B) or
from B alone as PDF, using DITA-OT 4.4 and the plugin
`com.aufweiss01.pdf`. Checks `publishing/design-values.xml` (structure
and content) itself and renders a title page and an imprint from
field-based topics.

## What this repository does - and what it does not

- **Does:** PDF generation; fixed structure of hazard statements (based
  on ANSI Z535, not formally compliant); title page (built-in DITA-OT
  mechanism, adapted) and imprint (own page); check of
  `design-values.xml` (structure with its own DTD, content with script
  logic); merge of the design values from A and B; protection of the
  source files during the DITA-OT run.
- **Does not:** DITA content validation (`dita_validation`), link check
  (`link_validation`), metadata rules (`metadata_validation`),
  terminology (`terminology_validation`), HTML publication
  (`html_publication`, independent, reads the same `design-values.xml`
  on its own).

## Title page and imprint

Both are topics marked with `@outputclass` (`titlepage` / `imprint`) on
the `topicref` in the root map; no DTD of their own. They are standard
topics in `shared_content`.

- **Title page** uses the built-in DITA-OT title page (adapted), no page
  in the body flow. It is optional - without a `titlepage` topic there is
  no empty cover.
- **Imprint** is a page of its own with the regular header and footer.
- Field values come from keys (`<ph keyref="..."/>` in the field
  paragraphs). `doc-type`/`doc-id` are currently read from the
  `<topicmeta>` of the root map (to be changed to keys with DITA-052).

**Maps without normal topics** (DITA-010): a map with only title page
and imprint gives title page, table of contents and imprint; a map
without any topic (e.g. a freshly created product repository) gives a
title page with the map title. The content area is only created when
there are topics.

## Source protection

DITA-OT 4.4 can write its preprocessed intermediate files over source
files that lie outside the folder of the input map (`keydef`, `conref`,
`conkeyref`; configuration protocol, section 4). This module therefore:

- calls DITA-OT with `-Dclean-preprocess.use-result-filename=false`;
- compares checksums of all `.dita`/`.ditamap` files below the folder of
  the root map before and after the build. A modified, deleted or added
  file blocks the build with a restore hint (`git restore <file>`,
  inside the submodule of B `git submodule update --force`).

## Structure

```
pdf_publication/
├── README.md                            <- this file
├── .github/actions/publish/
│   ├── action.yml                       <- composite action, called from A/B
│   ├── check_design_values.py           <- structure and content check, merge A/B
│   └── build_pdf.py                     <- plugin installation, PDF build, evaluation
├── plugin/com.aufweiss01.pdf/           <- DITA-OT plugin
│   ├── plugin.xml
│   ├── integrator.xml
│   └── cfg/
│       ├── catalog.xml
│       └── fo/
│           ├── attrs/custom.xsl         <- heading-color from A/B, other attributes fixed
│           └── xsl/custom.xsl           <- hazard statement, title page, imprint
├── schema/
│   ├── design-values.dtd                <- DTD (structure of design-values.xml)
│   └── catalog.xml                      <- resolves the name "design-values.dtd" locally
└── tests/
    ├── test_check_design_values.py      <- real tests against schema/ (no mocking)
    └── test_build_pdf.py                <- mocked tests (no real DITA-OT run)
```

## Call from A or B

```yaml
- uses: <account>/pdf_publication/.github/actions/publish@v1.0.0
  with:
    project-design-values: publishing/design-values.xml   # from A, default
    shared-design-values: contents/shared/publishing/design-values.xml  # from B, optional
    root: contents/project_content.ditamap                # B only: contents/shared_content.ditamap
    output-folder: output/pdf
```

`<account>` is the GitHub account that holds the modules (e.g.
`my-account`). The calling pipeline enters the version (`@v1.0.0`)
explicitly; it is never updated automatically (configuration protocol,
section 6).

## Practical notes

**Override direction is "A wins".** On field overlap in
`design-values.xml` the value from A is used - binding field-by-field
override pattern for E, G and H (configuration protocol, sections 4 and
6).

**Only `heading-color` is a checked field.** Further layout values are
fixed structure in the plugin, not fields in `design-values.xml`. An
unknown field or a value in the wrong format only gives a warning.

**The design-values check never blocks, the DITA-OT build does.**
Structure and content findings in `design-values.xml` are warnings.
Messages with severity `E`/`F` in the DITA-OT log, a non-zero DITA-OT
exit code or changed source files block the build (return code 1). The
log is evaluated by message ID, not by the DITA-OT exit code alone (it
is unreliable).

**`design-values-merged.xml` is never committed.** It is created on
every run in `plugin/com.aufweiss01.pdf/cfg/fo/attrs/` and is listed in
`.gitignore`.

**xmllint and xmlcatalog are needed** for the design-values check
(package `libxml2-utils`). The composite action installs them if
missing; for local test runs they must be installed manually.

**DITA-OT is provided by this module itself** (no shared setup module,
configuration protocol, section 4), cached with `actions/cache` (key
`dita-ot-4.4.0`). No `setup-java` is needed on `ubuntu-24.04`.

**The plugin is reloaded automatically.** `build_pdf.py` copies the
plugin and then runs `dita install` (no argument). This is required in
DITA-OT 4.4 - otherwise the copied plugin is not detected
(`[DOTA001F] 'aufweiss01-pdf' is not a recognized transformation type`).

**Repository visibility:** if this repository is private, access for
the calling repositories must be granted under Settings > Actions >
General > Access (see ticket DITA-037).

## Running the tests locally

```
python -m unittest discover -s tests -v
```

`test_check_design_values.py` runs against the shipped `schema/` files
(needs `xmllint`/`xmlcatalog`). `test_build_pdf.py` is fully mocked and
needs no DITA-OT installation.
