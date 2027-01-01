import Link from "next/link";

export default function MethodologyPage() {
  return (
    <main className="methodology-shell">
      <Link className="back-link" href="/">← Return to investigation</Link>
      <p className="eyebrow">METHOD</p>
      <h1>How TruthTrace investigates a claim</h1>
      <p className="methodology-intro">
        TruthTrace builds an evidence trail from a submitted message. It is an
        investigation aid—not an oracle or a substitute for expert judgment.
      </p>

      <ol className="method-steps">
        <li>
          <span>01</span>
          <div>
            <h2>Extract factual statements</h2>
            <p>
              Gemini identifies up to three testable claims and translates them
              into English. Political or viral narratives are split into
              checkable factual propositions; opinions and claims about hidden
              motives are not treated as facts. For screenshots, the image is
              sent for multimodal claim extraction; the uploaded image itself is
              not saved.
            </p>
          </div>
        </li>
        <li>
          <span>02</span>
          <div>
            <h2>Retrieve scholarly sources</h2>
            <p>
              OpenAlex is queried for up to 50 article or review abstracts.
              When configured, Google Fact Check Tools is also searched for
              previously published claim reviews. Sentence Transformers embeds
              the claim and abstracts, then ranks the candidates; the five
              closest are examined.
            </p>
          </div>
        </li>
        <li>
          <span>03</span>
          <div>
            <h2>Judge evidence and verify quotations</h2>
            <p>
              Gemini labels each abstract as supporting, contradicting, or
              unaddressed. An item counts only if its quotation matches the
              original abstract after Unicode, case, and whitespace
              normalization. Duplicate works are counted once.
            </p>
          </div>
        </li>
        <li>
          <span>04</span>
          <div>
            <h2>Build an evidence graph</h2>
            <p>
              The graph connects a claim node to the scholarly works whose
              checked excerpts support or contradict it. The relationships and
              findings are stored in the configured database (SQLite locally or
              PostgreSQL when configured); Neo4j is not required for this MVP.
            </p>
          </div>
        </li>
      </ol>

      <section className="method-panel">
        <p className="eyebrow">NO PROBABILITY SCORE</p>
        <h2>Read the verdict with its evidence count</h2>
        <p>
          TruthTrace shows the number of quote-verified abstracts that support
          or contradict each claim instead of turning a small sample into a
          0–100 confidence score. “Supported” means at least one retrieved
          abstract passed the quote and relevance checks with a supporting
          stance; it does not mean the system calculated the probability that
          the claim is true. Check the source links, dates, and context.
        </p>
      </section>

      <section className="method-panel">
        <p className="eyebrow">SOURCE SIGNALS</p>
        <h2>What source badges show</h2>
        <p>
          OpenAlex indexing, publication type, venue, DOI availability, and
          citation count are displayed as metadata signals. They are not an
          endorsement, peer-review guarantee, or an objective credibility
          rating. Citation counts may favor older publications.
        </p>
      </section>
      <section className="method-panel">
        <p className="eyebrow">POLITICAL &amp; NARRATIVE CLAIMS</p>
        <h2>Separate existing reviews from TruthTrace&apos;s evidence assessment</h2>
        <p>
          Existing fact-check reviews are linked with the publisher&apos;s own rating
          and are displayed as references only; they do not determine the
          verdict. TruthTrace evaluates extracted factual
          propositions individually. It does not infer a speaker&apos;s intent or
          label an entire political narrative true or false.
        </p>
      </section>
      <section className="method-panel limitations">
        <p className="eyebrow">LIMITS &amp; DATA</p>
        <h2>Use the evidence in context</h2>
        <ul>
          <li>
            Coverage is limited to OpenAlex-indexed scholarly articles and
            reviews with abstracts. Everyday facts, current events, and local
            claims may have no suitable source.
          </li>
          <li>
            Political fact-check lookup requires a separately configured
            Google Fact Check Tools API key and only finds reviews indexed by
            that service. It is not a comprehensive search of official records;
            primary government and election sources still need to be checked.
          </li>
          <li>
            Abstracts omit methods and context from full papers. Semantic
            relevance is not evidence of support.
          </li>
          <li>
            Your submission is sent to Gemini; its generated search query is
            sent to OpenAlex. Raw text and image files are not stored, but
            extracted claims and findings are saved in the configured database
            until its administrators remove them. Local development defaults to
            SQLite; PostgreSQL can be configured for deployment.
          </li>
          <li>
            A lack of retrieved support does not prove a claim false. Verify
            important findings with original sources and qualified experts.
          </li>
        </ul>
        <strong>TruthTrace is not professional advice.</strong>
      </section>
    </main>
  );
}
