<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="2.0"
  xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
  xmlns:fo="http://www.w3.org/1999/XSL/Format"
  xmlns:xs="http://www.w3.org/2001/XMLSchema"
  xmlns:dita-ot="http://dita-ot.sourceforge.net/ns/201007/dita-ot"
  xmlns:opentopic="http://www.idiominc.com/opentopic"
  xmlns:pdfpub="urn:aufweiss:pdf-publication"
  exclude-result-prefixes="xs dita-ot pdfpub">

  <!-- Hazard statement template -->
  <!-- Structure fixed in the module (based on ANSI Z535, standards decision), protocol section 7 G -->
  <xsl:template match="*[contains(@class,' topic/note ')][@type='warning']">
    <xsl:variable name="symbolHref"
                  select="*[contains(@class,' hazard-d/hazardsymbol ')]/@href"/>
    <fo:table xsl:use-attribute-sets="hazardstatement">
      <fo:table-column xsl:use-attribute-sets="hazardstatement.image.column"/>
      <fo:table-column xsl:use-attribute-sets="hazardstatement.content.column"/>
      <fo:table-body>
        <!-- Row 1: title row with signal word -->
        <fo:table-row keep-with-next="always">
          <fo:table-cell xsl:use-attribute-sets="hazardstatement.title hazardstatement.title.warning">
            <fo:block>
              <fo:inline>
                <xsl:call-template name="getVariable">
                  <xsl:with-param name="id" select="'Warning'"/>
                </xsl:call-template>
              </fo:inline>
            </fo:block>
          </fo:table-cell>
        </fo:table-row>
        <!-- Row 2: symbol left, content right -->
        <fo:table-row>
          <fo:table-cell xsl:use-attribute-sets="hazardstatement.image">
            <xsl:apply-templates select="*[contains(@class,' hazard-d/hazardsymbol ')]"/>
          </fo:table-cell>
          <fo:table-cell xsl:use-attribute-sets="hazardstatement.content">
            <xsl:apply-templates select="*[contains(@class,' hazard-d/messagepanel ')]"/>
          </fo:table-cell>
        </fo:table-row>
      </fo:table-body>
    </fo:table>
  </xsl:template>

  <!-- messagepanel: output child elements explicitly. Child elements that are not -->
  <!-- handled explicitly would be output twice by the default mode (finding from v8). -->
  <xsl:template match="*[contains(@class,' hazard-d/messagepanel ')]">
    <xsl:apply-templates select="*[contains(@class,' hazard-d/typeofhazard ')]"/>
    <xsl:apply-templates select="*[contains(@class,' hazard-d/consequence ')]"/>
    <xsl:apply-templates select="*[contains(@class,' hazard-d/howtoavoid ')]"/>
  </xsl:template>

  <xsl:template match="*[contains(@class,' hazard-d/typeofhazard ')]">
    <fo:block xsl:use-attribute-sets="p"><xsl:apply-templates/></fo:block>
  </xsl:template>

  <xsl:template match="*[contains(@class,' hazard-d/consequence ')]">
    <fo:block xsl:use-attribute-sets="p"><xsl:apply-templates/></fo:block>
  </xsl:template>

  <xsl:template match="*[contains(@class,' hazard-d/howtoavoid ')]">
    <fo:block xsl:use-attribute-sets="p"><xsl:apply-templates/></fo:block>
  </xsl:template>

  <!-- Simple list with dashes -->
  <xsl:template match="*[contains(@class,' topic/sl ')]">
    <fo:list-block xsl:use-attribute-sets="sl">
      <xsl:apply-templates/>
    </fo:list-block>
  </xsl:template>

  <xsl:template match="*[contains(@class,' topic/sli ')]">
    <fo:list-item xsl:use-attribute-sets="sli">
      <fo:list-item-label end-indent="label-end()">
        <fo:block>–</fo:block>
      </fo:list-item-label>
      <fo:list-item-body start-indent="body-start()">
        <fo:block><xsl:apply-templates/></fo:block>
      </fo:list-item-body>
    </fo:list-item>
  </xsl:template>

  <!-- ================================================================ -->
  <!-- Title page and imprint (protocol section 7 G, decided 5 September 2026; title page -->
  <!-- switched to the built-in DITA-OT title page on 11 September 2026). Structure logic -->
  <!-- fixed in the module. -->
  <!-- -->
  <!-- TITLE PAGE: uses and adapts the built-in DITA-OT mechanism -->
  <!-- (createFrontMatter/createFrontCoverContents, front-matter.xsl) with its own existing -->
  <!-- page-sequence ("front-matter" master); own layout ONLY by overriding -->
  <!-- createFrontCoverContents. The values come from a topic with outputclass="titlepage" -->
  <!-- (pure data source, NOT rendered as a page of its own - see the exclusion from the -->
  <!-- body flow below). Verified with DITA-OT 4.4. -->
  <!-- -->
  <!-- IMPRINT: own page-sequence. DITA-OT has no built-in mechanism for a second special -->
  <!-- page of this kind, so it is taken out of the common body flow at map level -->
  <!-- (mode="generatePageSequences"). An override on topic/topic would not create a page -->
  <!-- break, because fo:page-sequence cannot be nested in an open fo:flow. -->
  <!-- -->
  <!-- Two reference mechanisms for field values (see modul_g_struktur.md): -->
  <!--  1. keyref fields (product name, company name, address, ...): the author puts -->
  <!--     <ph keyref="..."/> into the respective <p outputclass="...">. DITA-OT resolves -->
  <!--     the keyref during preprocessing, before these FO templates run - only the -->
  <!--     resolved text is read here (pdfpub:field-text() below). -->
  <!--  2. Map metadata fields (doc-type, doc-id): the <p outputclass="..."> stays EMPTY -->
  <!--     in the source topic - the value is read from <topicmeta><othermeta> of the -->
  <!--     root map (protocol section 7 A). To be changed to keys with DITA-052. -->
  <!-- -->
  <!-- Empty fields (no key value or no map metadata value) are suppressed completely, -->
  <!-- not shown as an empty line. -->
  <!-- ================================================================ -->

  <xsl:function name="pdfpub:field-text" as="xs:string">
    <xsl:param name="topic" as="element()"/>
    <xsl:param name="outputclass" as="xs:string"/>
    <xsl:sequence select="normalize-space(string(
        ($topic//*[contains(@class,' topic/body ')]/*[contains(@class,' topic/p ')]
            [tokenize(@outputclass,'\s+') = $outputclass])[1]
    ))"/>
  </xsl:function>

  <xsl:variable name="pdfpub:map-doc-type" as="xs:string"
      select="normalize-space(string(
          ($map//*[contains(@class,' map/topicmeta ')]/*[contains(@class,' topic/othermeta ')]
              [@name='doc-type'])[1]/@content
      ))"/>
  <xsl:variable name="pdfpub:map-doc-id" as="xs:string"
      select="normalize-space(string(
          ($map//*[contains(@class,' map/topicmeta ')]/*[contains(@class,' topic/othermeta ')]
              [@name='doc-id'])[1]/@content
      ))"/>

  <!-- Source topic of the title page (outputclass="titlepage") - pure data source -->
  <xsl:variable name="pdfpub:titlepage-topic" as="element()?"
      select="($map//*[contains(@class,' map/topicref ')]
                  [tokenize(@outputclass,'\s+') = 'titlepage'] /
               key('topic-id', @id))[1]"/>

  <!-- No empty cover: the front-matter page-sequence is only created when a titlepage -->
  <!-- topic exists (title page stays optional) or the document has no other page -->
  <!-- (DITA-010, see below). Without this override $generate-front-cover = true() -->
  <!-- (basic-settings.xsl) would create an empty cover page. -->
  <!-- DITA-010: Is there content for the body area? The body page-sequence (see    -->
  <!-- generatePageSequences below) renders the top-level topicrefs except titlepage -->
  <!-- and imprint; a topicref without its own topic passes on to its children       -->
  <!-- (generatePageSequenceFromTopicref, root-processing.xsl). So the body has      -->
  <!-- content exactly when one of these topicrefs or one of their descendants       -->
  <!-- references a topic. Keydefs and empty topicheads produce nothing.            -->
  <xsl:variable name="pdfpub:has-body-topics" as="xs:boolean"
      select="exists(/*/opentopic:map/*[contains(@class,' map/topicref ')]
                         [empty(tokenize(@outputclass,'\s+')[. = ('titlepage','imprint')])]
                         /descendant-or-self::*[contains(@class,' map/topicref ')]
                         [exists(key('topic-id', @id))])"/>

  <xsl:variable name="pdfpub:has-imprint" as="xs:boolean"
      select="exists(/*/opentopic:map/*[contains(@class,' map/topicref ')]
                         [tokenize(@outputclass,'\s+') = 'imprint']
                         [exists(key('topic-id', @id))])"/>

  <!-- DITA-010: Map without any page content (e.g. freshly created A without B and -->
  <!-- without own topics). FOP needs at least one page; as in standard PDF2 the   -->
  <!-- cover page then shows the map title (see createFrontCoverContents).        -->
  <xsl:variable name="pdfpub:empty-document" as="xs:boolean"
      select="empty($pdfpub:titlepage-topic) and not($pdfpub:has-body-topics) and not($pdfpub:has-imprint)"/>

  <xsl:variable name="generate-front-cover"
      select="exists($pdfpub:titlepage-topic) or $pdfpub:empty-document"/>

  <!-- Override of the built-in title page content (front-matter.xsl; base mechanism -->
  <!-- unchanged: master, insertFrontMatterStaticContents, __frontmatter container). -->
  <!-- NOTE: the enclosing fo:block-container (front-matter.xsl, not overridden) needs at -->
  <!-- least one block child according to FOP. The content is therefore computed into a -->
  <!-- variable first and copied into the visible block only if there is content; otherwise -->
  <!-- an empty fo:block (a real build crash [PDFX013F] was observed without it). -->
  <xsl:template name="createFrontCoverContents">
    <xsl:variable name="fields">
      <xsl:if test="$pdfpub:titlepage-topic">

        <xsl:variable name="productImage"
            select="($pdfpub:titlepage-topic//*[contains(@class,' topic/image ')]
                        [tokenize(@outputclass,'\s+') = 'product-image'])[1]"/>
        <xsl:if test="$productImage">
          <fo:block xsl:use-attribute-sets="titlepage.product-image">
            <xsl:apply-templates select="$productImage"/>
          </fo:block>
        </xsl:if>

        <xsl:variable name="productName" select="pdfpub:field-text($pdfpub:titlepage-topic, 'product-name')"/>
        <xsl:if test="$productName != ''">
          <fo:block xsl:use-attribute-sets="titlepage.product-name">
            <xsl:value-of select="$productName"/>
          </fo:block>
        </xsl:if>

        <xsl:variable name="productVersion" select="pdfpub:field-text($pdfpub:titlepage-topic, 'product-version')"/>
        <xsl:if test="$productVersion != ''">
          <fo:block xsl:use-attribute-sets="titlepage.product-version">
            <xsl:value-of select="$productVersion"/>
          </fo:block>
        </xsl:if>

        <xsl:if test="$pdfpub:map-doc-type != ''">
          <fo:block xsl:use-attribute-sets="titlepage.doc-type">
            <xsl:value-of select="$pdfpub:map-doc-type"/>
          </fo:block>
        </xsl:if>

        <xsl:if test="$pdfpub:map-doc-id != ''">
          <fo:block xsl:use-attribute-sets="titlepage.doc-id">
            <xsl:value-of select="$pdfpub:map-doc-id"/>
          </fo:block>
        </xsl:if>

        <xsl:variable name="companyName" select="pdfpub:field-text($pdfpub:titlepage-topic, 'company-name')"/>
        <xsl:if test="$companyName != ''">
          <fo:block xsl:use-attribute-sets="titlepage.company-name">
            <xsl:value-of select="$companyName"/>
          </fo:block>
        </xsl:if>

        <xsl:variable name="docDate" select="pdfpub:field-text($pdfpub:titlepage-topic, 'doc-date')"/>
        <xsl:if test="$docDate != ''">
          <fo:block xsl:use-attribute-sets="titlepage.doc-date">
            <xsl:value-of select="$docDate"/>
          </fo:block>
        </xsl:if>

        <xsl:variable name="logos"
            select="$pdfpub:titlepage-topic//*[contains(@class,' topic/image ')]
                       [tokenize(@outputclass,'\s+') = 'logo']"/>
        <xsl:if test="$logos">
          <fo:block xsl:use-attribute-sets="titlepage.logo-container">
            <xsl:for-each select="$logos">
              <xsl:apply-templates select="."/>
            </xsl:for-each>
          </fo:block>
        </xsl:if>

      </xsl:if>
    </xsl:variable>
    <xsl:choose>
      <xsl:when test="$fields/*">
        <fo:block xsl:use-attribute-sets="titlepage.block">
          <xsl:copy-of select="$fields/*"/>
        </fo:block>
      </xsl:when>
      <xsl:when test="$pdfpub:empty-document">
        <!-- DITA-010: document without any other page - map title as in the standard -->
        <!-- cover (createFrontCoverContents, front-matter.xsl, first branch).        -->
        <fo:block xsl:use-attribute-sets="__frontmatter__title">
          <xsl:apply-templates select="$map/*[contains(@class,' topic/title ')][1]"/>
        </fo:block>
      </xsl:when>
      <xsl:otherwise>
        <!-- No titlepage topic OR all fields empty (title page stays optional) - -->
        <!-- still return at least one empty block. -->
        <fo:block/>
      </xsl:otherwise>
    </xsl:choose>
  </xsl:template>

  <!-- Map level: take the imprint out of the common body flow (see explanation above). -->
  <!-- The title page is not rendered here (see createFrontCoverContents) but must still be -->
  <!-- excluded from the body flow, otherwise it appears a second time as a body page. -->
  <!-- Otherwise taken from root-processing.xsl (changes for DITA-010 marked). -->
  <xsl:template match="*[contains(@class, ' map/map ')]" mode="generatePageSequences">
    <xsl:call-template name="createFrontMatter"/>
    <xsl:call-template name="createToc"/>

    <xsl:for-each select="opentopic:map/*[contains(@class,' map/topicref ')]
                              [tokenize(@outputclass,'\s+') = 'imprint']">
      <xsl:variable name="referencedTopic" select="key('topic-id', @id)" as="element()*"/>
      <xsl:apply-templates select="$referencedTopic" mode="pdfpub:renderImprint"/>
    </xsl:for-each>

    <xsl:choose>
      <xsl:when test="$map-based-page-sequence-generation">
        <!-- DITA-010: body page-sequence only with content. An empty fo:flow is      -->
        <!-- invalid XSL-FO, FOP aborts with [PDFX013F] (map with only titlepage and  -->
        <!-- imprint, or without any topic). Same pattern as createToc in toc.xsl:    -->
        <!-- no page-sequence without content.                                        -->
        <xsl:if test="$pdfpub:has-body-topics">
          <fo:page-sequence master-reference="ditamap-body-sequence" xsl:use-attribute-sets="page-sequence.body">
            <xsl:call-template name="startPageNumbering"/>
            <xsl:call-template name="insertBodyStaticContents"/>
            <fo:flow flow-name="xsl-region-body">
              <xsl:for-each select="opentopic:map/*[contains(@class, ' map/topicref ')]
                                         [empty(tokenize(@outputclass,'\s+')[. = ('titlepage','imprint')])]">
                <xsl:apply-templates select="." mode="generatePageSequenceFromTopicref"/>
              </xsl:for-each>
            </fo:flow>
          </fo:page-sequence>
        </xsl:if>
        <xsl:call-template name="createIndex"/>
      </xsl:when>
      <!-- legacy topic based page-sequence generation -->
      <xsl:otherwise>
        <xsl:apply-templates/>
      </xsl:otherwise>
    </xsl:choose>
    <xsl:call-template name="createBackCover"/>
  </xsl:template>

  <!-- Imprint: own page-sequence, header and footer stay active. -->
  <!-- Generic field rendering (design decision, see modul_g_struktur.md): one pass in -->
  <!-- document order over the paragraphs of the topic. Only five real special cases are -->
  <!-- coded explicitly (value from the map for doc-type/doc-id; own attribute set for -->
  <!-- company-name; street/house-number and postal-code/city joined on one line; -->
  <!-- paragraphs without outputclass as free text). Every other field with outputclass is -->
  <!-- rendered with the standard field style (imprint.field) - a new field needs NO change -->
  <!-- to this stylesheet. The visible order follows the paragraph order in the imprint topic. -->
  <xsl:template match="*[contains(@class,' topic/topic ')]" mode="pdfpub:renderImprint">
    <xsl:variable name="topicNode" select="."/>
    <fo:page-sequence master-reference="ditamap-body-sequence" xsl:use-attribute-sets="page-sequence.body">
      <xsl:call-template name="startPageNumbering"/>
      <xsl:call-template name="insertBodyStaticContents"/>
      <fo:flow flow-name="xsl-region-body">
        <fo:block>

          <xsl:for-each select="*[contains(@class,' topic/body ')]/*[contains(@class,' topic/p ')]">
            <xsl:variable name="oc" select="normalize-space(@outputclass)"/>
            <xsl:choose>

              <!-- Special case 1: doc-type/doc-id - value comes from the map (othermeta), -->
              <!-- not from this paragraph (deliberately empty in the topic). -->
              <xsl:when test="tokenize($oc,'\s+') = 'doc-type'">
                <xsl:if test="$pdfpub:map-doc-type != ''">
                  <fo:block xsl:use-attribute-sets="imprint.field"><xsl:value-of select="$pdfpub:map-doc-type"/></fo:block>
                </xsl:if>
              </xsl:when>
              <xsl:when test="tokenize($oc,'\s+') = 'doc-id'">
                <xsl:if test="$pdfpub:map-doc-id != ''">
                  <fo:block xsl:use-attribute-sets="imprint.field"><xsl:value-of select="$pdfpub:map-doc-id"/></fo:block>
                </xsl:if>
              </xsl:when>

              <!-- Special case 2: company-name - own attribute set (imprint.field-label). -->
              <xsl:when test="tokenize($oc,'\s+') = 'company-name'">
                <xsl:variable name="companyName" select="normalize-space(string(.))"/>
                <xsl:if test="$companyName != ''">
                  <fo:block xsl:use-attribute-sets="imprint.field-label"><xsl:value-of select="$companyName"/></fo:block>
                </xsl:if>
              </xsl:when>

              <!-- Special case 3: street and house number on one line. -->
              <xsl:when test="tokenize($oc,'\s+') = 'street'">
                <xsl:variable name="houseNumber" select="pdfpub:field-text($topicNode, 'house-number')"/>
                <xsl:variable name="streetText" select="normalize-space(string(.))"/>
                <xsl:if test="$streetText != '' or $houseNumber != ''">
                  <fo:block xsl:use-attribute-sets="imprint.field">
                    <xsl:value-of select="normalize-space(concat($streetText, ' ', $houseNumber))"/>
                  </fo:block>
                </xsl:if>
              </xsl:when>
              <!-- house-number is handled together with street above, skipped here. -->
              <xsl:when test="tokenize($oc,'\s+') = 'house-number'"/>

              <!-- Special case 4: postal code and city on one line. -->
              <xsl:when test="tokenize($oc,'\s+') = 'postal-code'">
                <xsl:variable name="city" select="pdfpub:field-text($topicNode, 'city')"/>
                <xsl:variable name="postalCode" select="normalize-space(string(.))"/>
                <xsl:if test="$postalCode != '' or $city != ''">
                  <fo:block xsl:use-attribute-sets="imprint.field">
                    <xsl:value-of select="normalize-space(concat($postalCode, ' ', $city))"/>
                  </fo:block>
                </xsl:if>
              </xsl:when>
              <!-- city is handled together with postal-code above, skipped here. -->
              <xsl:when test="tokenize($oc,'\s+') = 'city'"/>

              <!-- Special case 5: paragraphs WITHOUT any outputclass - free legal text. -->
              <xsl:when test="not($oc)">
                <fo:block xsl:use-attribute-sets="imprint.body-text">
                  <xsl:apply-templates/>
                </fo:block>
              </xsl:when>

              <!-- Generic case: every other field with outputclass (currently e.g. -->
              <!-- product-name, product-version, business-unit, legal-name, -->
              <!-- address-addition, doc-date; later e.g. website, email) is rendered -->
              <!-- with imprint.field, without the field name being known here. -->
              <xsl:otherwise>
                <xsl:variable name="fieldText" select="normalize-space(string(.))"/>
                <xsl:if test="$fieldText != ''">
                  <fo:block xsl:use-attribute-sets="imprint.field"><xsl:value-of select="$fieldText"/></fo:block>
                </xsl:if>
              </xsl:otherwise>

            </xsl:choose>
          </xsl:for-each>

        </fo:block>
      </fo:flow>
    </fo:page-sequence>
  </xsl:template>

</xsl:stylesheet>
