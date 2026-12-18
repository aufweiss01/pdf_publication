<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="2.0"
  xmlns:xsl="http://www.w3.org/1999/XSL/Transform">

  <!-- Design value from A/B, merged by check_design_values.py into -->
  <!-- cfg/fo/attrs/design-values-merged.xml (protocol section 6; override direction: -->
  <!-- A wins on field overlap, same for G and H) -->
  <xsl:variable name="design-values" select="document('design-values-merged.xml')"/>
  <xsl:variable name="heading-color"
      select="$design-values/design-value-set/design-value[@field='heading-color']/@value"/>

  <xsl:attribute-set name="common.title">
    <xsl:attribute name="color"><xsl:value-of select="$heading-color"/></xsl:attribute>
  </xsl:attribute-set>

  <!-- From here on: pure structure logic, no design value, unchanged from the predecessor -->
  <!-- project (v8 section 12, layout based on ANSI Z535, fixed in the module, protocol section 7) -->

  <!-- Hazard statement table: no page break -->
  <xsl:attribute-set name="hazardstatement">
    <xsl:attribute name="keep-together.within-page">always</xsl:attribute>
  </xsl:attribute-set>

  <!-- Hazard statement content cell: allow line breaks -->
  <xsl:attribute-set name="hazardstatement.content">
    <xsl:attribute name="keep-together">auto</xsl:attribute>
  </xsl:attribute-set>

  <!-- Simple list in hazard statements -->
  <xsl:attribute-set name="sl">
    <xsl:attribute name="provisional-distance-between-starts">10mm</xsl:attribute>
    <xsl:attribute name="provisional-label-separation">2mm</xsl:attribute>
  </xsl:attribute-set>

  <xsl:attribute-set name="sli">
    <xsl:attribute name="space-after">2pt</xsl:attribute>
  </xsl:attribute-set>

  <!-- Title page and imprint (protocol section 7 G, decided 5 September 2026). -->
  <!-- Structure logic: own topics and FO templates instead of <bookmap>, see -->
  <!-- fo/xsl/custom.xsl for the outputclass detection. The attributes here are pure -->
  <!-- layout values, not design values from design-values.xml (deliberately -->
  <!-- independent of heading-color, see modul_g_struktur.md). -->

  <!-- The built-in DITA-OT title page (createFrontMatter/createFrontCoverContents) is -->
  <!-- used and adapted instead of being replaced by an own page-sequence. -->
  <!-- generate-front-cover is NOT set here but in fo/xsl/custom.xsl, coupled to the -->
  <!-- existence of a titlepage topic (avoids an empty cover page) - see there. -->

  <!-- DITA-052: title page counted in roman numbers like imprint and table of -->
  <!-- contents (no number is shown on these pages). -->
  <xsl:attribute-set name="page-sequence.cover">
    <xsl:attribute name="format">i</xsl:attribute>
  </xsl:attribute-set>

  <!-- DITA-052: the content restarts with page 1. Without this, FOP would add an -->
  <!-- empty page after the table of contents so that page 1 is a right-hand page. -->
  <xsl:attribute-set name="page-sequence.toc">
    <xsl:attribute name="force-page-count">no-force</xsl:attribute>
  </xsl:attribute-set>

  <xsl:attribute-set name="titlepage.block">
    <xsl:attribute name="text-align">center</xsl:attribute>
    <xsl:attribute name="space-before">20mm</xsl:attribute>
  </xsl:attribute-set>

  <xsl:attribute-set name="titlepage.product-name">
    <xsl:attribute name="font-size">28pt</xsl:attribute>
    <xsl:attribute name="font-weight">bold</xsl:attribute>
    <xsl:attribute name="space-before">40mm</xsl:attribute>
  </xsl:attribute-set>

  <xsl:attribute-set name="titlepage.product-version">
    <xsl:attribute name="font-size">16pt</xsl:attribute>
    <xsl:attribute name="space-before">4mm</xsl:attribute>
  </xsl:attribute-set>

  <xsl:attribute-set name="titlepage.doc-type">
    <xsl:attribute name="font-size">14pt</xsl:attribute>
    <xsl:attribute name="space-before">8mm</xsl:attribute>
  </xsl:attribute-set>

  <xsl:attribute-set name="titlepage.company-name">
    <xsl:attribute name="font-size">14pt</xsl:attribute>
    <xsl:attribute name="space-before">30mm</xsl:attribute>
  </xsl:attribute-set>

  <xsl:attribute-set name="titlepage.product-image">
    <xsl:attribute name="space-before">10mm</xsl:attribute>
    <xsl:attribute name="text-align">center</xsl:attribute>
  </xsl:attribute-set>

  <xsl:attribute-set name="titlepage.logo-container">
    <xsl:attribute name="space-before">15mm</xsl:attribute>
    <xsl:attribute name="text-align">center</xsl:attribute>
  </xsl:attribute-set>

  <!-- Logo/product image size: NO attribute set of its own - standard DITA way via -->
  <!-- @scale/@width/@height on the <image> element in the topic. An FO attribute set -->
  <!-- on the container would not apply (the image size comes from the base template -->
  <!-- for topic/image, not from the wrapper block). -->

  <!-- Imprint: plain, left-aligned; header and footer stay active -->
  <xsl:attribute-set name="imprint.field">
    <xsl:attribute name="font-size">10pt</xsl:attribute>
    <xsl:attribute name="space-before">2pt</xsl:attribute>
  </xsl:attribute-set>

  <xsl:attribute-set name="imprint.field-label">
    <xsl:attribute name="font-weight">bold</xsl:attribute>
    <xsl:attribute name="space-before">6mm</xsl:attribute>
  </xsl:attribute-set>

  <xsl:attribute-set name="imprint.body-text">
    <xsl:attribute name="font-size">9pt</xsl:attribute>
    <xsl:attribute name="space-before">6mm</xsl:attribute>
  </xsl:attribute-set>

</xsl:stylesheet>
