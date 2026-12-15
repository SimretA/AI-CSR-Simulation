import "./ScenarioText.style.css";

const BULLET = /^\s*[-*]\s+(.*)$/;
const LABELED = /^([^:]{1,40}):\s+(.+)$/;
const SUBHEAD = /^([A-Za-z][^:]{0,40}):\s*$/;

function parseBlocks(text) {
  if (!text?.trim()) return [];
  const lines = text.replace(/\r\n/g, "\n").split("\n");
  const blocks = [];
  let paragraph = [];
  let bullets = [];

  function flushParagraph() {
    if (!paragraph.length) return;
    blocks.push({ type: "paragraph", text: paragraph.join(" ").trim() });
    paragraph = [];
  }

  function flushBullets() {
    if (!bullets.length) return;
    blocks.push({ type: "list", items: bullets });
    bullets = [];
  }

  for (const raw of lines) {
    const line = raw.trimEnd();
    const trimmed = line.trim();
    if (!trimmed) {
      flushParagraph();
      flushBullets();
      continue;
    }

    const bullet = trimmed.match(BULLET);
    if (bullet) {
      flushParagraph();
      const body = bullet[1].trim();
      const labeled = body.match(LABELED);
      bullets.push(
        labeled
          ? { label: labeled[1].trim(), text: labeled[2].trim() }
          : { text: body },
      );
      continue;
    }

    flushBullets();
    const subhead = trimmed.match(SUBHEAD);
    if (subhead) {
      flushParagraph();
      blocks.push({ type: "subhead", text: subhead[1].trim() });
      continue;
    }

    paragraph.push(trimmed);
  }

  flushParagraph();
  flushBullets();
  return blocks;
}

export default function ScenarioText({ text, className = "" }) {
  const blocks = parseBlocks(text);
  if (!blocks.length) return null;

  return (
    <div className={`scenario-text ${className}`.trim()}>
      {blocks.map((block, index) => {
        if (block.type === "subhead") {
          return (
            <h3 key={index} className="scenario-text-subhead">
              {block.text}
            </h3>
          );
        }
        if (block.type === "list") {
          return (
            <ul key={index} className="scenario-text-list">
              {block.items.map((item, itemIndex) => (
                <li key={itemIndex}>
                  {item.label ? (
                    <>
                      <strong>{item.label}:</strong> {item.text}
                    </>
                  ) : (
                    item.text
                  )}
                </li>
              ))}
            </ul>
          );
        }
        return (
          <p key={index} className="scenario-text-paragraph">
            {block.text}
          </p>
        );
      })}
    </div>
  );
}
