import type { ClaimFinding } from "@/types";

type Props = {
  claim: ClaimFinding;
};

function wrapLabel(label: string, width: number, maxLines: number) {
  const words = label.split(/\s+/);
  const lines: string[] = [];
  let line = "";

  for (const word of words) {
    const next = line ? `${line} ${word}` : word;
    if (next.length > width && line) {
      lines.push(line);
      line = word;
    } else {
      line = next;
    }
    if (lines.length === maxLines) break;
  }

  if (lines.length < maxLines && line) lines.push(line);
  const consumed = lines.join(" ").length;
  if (consumed < label.length && lines.length) {
    lines[lines.length - 1] = `${lines.at(-1)?.slice(0, width - 1)}…`;
  }
  return lines;
}

export function KnowledgeGraphView({ claim }: Props) {
  const sources = claim.evidence.slice(0, 5);
  if (!sources.length) {
    return (
      <div className="graph-empty">
        No verified source nodes to display yet. The investigation still appears in your saved history.
      </div>
    );
  }

  const rowHeight = 84;
  const height = Math.max(180, sources.length * rowHeight + 32);
  const centerY = height / 2;
  const claimLines = wrapLabel(claim.original, 28, 3);

  return (
    <div className="graph-frame">
      <div className="graph-legend" aria-hidden="true">
        <span><i className="legend-dot supports" /> Supports</span>
        <span><i className="legend-dot contradicts" /> Contradicts</span>
      </div>
      <div className="graph-scroll">
        <svg
          className="knowledge-graph"
          viewBox={`0 0 820 ${height}`}
          role="img"
          aria-label={`Knowledge graph for ${claim.original} with ${sources.length} linked scholarly sources`}
        >
          <g className="claim-node">
            <rect x="18" y={centerY - 42} width="270" height="84" rx="15" />
            <text x="36" y={centerY - (claimLines.length - 1) * 9} className="node-kicker">
              FACTUAL CLAIM
            </text>
            {claimLines.map((line, index) => (
              <text
                key={index}
                x="36"
                y={centerY + 5 + index * 18}
                className="node-label"
              >
                {line}
              </text>
            ))}
          </g>
          {sources.map((source, index) => {
            const y = (index + 0.5) * (height / sources.length);
            const lines = wrapLabel(source.title, 35, 2);
            const stanceClass = source.stance;
            return (
              <g key={source.id} className={`source-node ${stanceClass}`}>
                <path
                  className="graph-edge"
                  d={`M 288 ${centerY} C 370 ${centerY}, 380 ${y}, 454 ${y}`}
                />
                <circle className="edge-dot" cx="454" cy={y} r="4" />
                <rect x="470" y={y - 29} width="330" height="58" rx="12" />
                <text x="488" y={y - 4} className="node-label">
                  {lines.map((line, lineIndex) => (
                    <tspan key={lineIndex} x="488" dy={lineIndex ? 16 : 0}>
                      {line}
                    </tspan>
                  ))}
                </text>
                <text x="488" y={y + 19} className="node-kicker">
                  {source.stance === "supports" ? "SUPPORTS" : "CONTRADICTS"} · {source.year ?? "YEAR N/A"}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
      <p className="graph-caption">
        Links represent quote-verified evidence, not certainty or causal proof.
      </p>
    </div>
  );
}
