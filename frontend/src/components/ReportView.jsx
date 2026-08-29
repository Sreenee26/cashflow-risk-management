export default function ReportView({ report }) {
  if (!report) return <p className="no-data">No report available.</p>;

  // Render markdown as basic HTML
  function renderMarkdown(md) {
    const lines = md.split("\n");
    const html = [];
    let i = 0;
    while (i < lines.length) {
      const line = lines[i];
      if (line.startsWith("# ")) {
        html.push(`<h1>${line.slice(2)}</h1>`);
      } else if (line.startsWith("## ")) {
        html.push(`<h2>${line.slice(3)}</h2>`);
      } else if (line.startsWith("### ")) {
        html.push(`<h3>${line.slice(4)}</h3>`);
      } else if (line.startsWith("---")) {
        html.push("<hr />");
      } else if (line.startsWith("- **")) {
        const match = line.match(/^- \*\*\[(.+?)\]\*\* \((.+?)\): (.+)$/);
        if (match) {
          html.push(`<div class="finding"><span class="badge severity-${match[1].toLowerCase()}">${match[1]}</span> <span class="finding-source">${match[2]}</span>: ${match[3]}</div>`);
        } else {
          html.push(`<li>${line.slice(2)}</li>`);
        }
      } else if (line.startsWith("- ")) {
        html.push(`<li>${line.slice(2)}</li>`);
      } else if (line.startsWith("|")) {
        // Table rows
        if (i + 1 < lines.length && lines[i + 1].includes("---")) {
          html.push("<table class='data-table'><thead>");
          const headers = line.split("|").filter(Boolean).map(h => h.trim());
          html.push(`<tr>${headers.map(h => `<th>${h}</th>`).join("")}</tr>`);
          html.push("</thead><tbody>");
          i += 2;
          while (i < lines.length && lines[i].startsWith("|")) {
            const cells = lines[i].split("|").filter(Boolean).map(c => c.trim());
            html.push(`<tr>${cells.map(c => `<td>${c}</td>`).join("")}</tr>`);
            i++;
          }
          html.push("</tbody></table>");
          continue;
        }
      } else if (line.startsWith("1. ")) {
        html.push(`<li>${line.slice(3)}</li>`);
      } else if (line.trim() === "") {
        html.push("<br />");
      } else {
        html.push(`<p>${line}</p>`);
      }
      i++;
    }
    return html.join("\n");
  }

  return (
    <div className="report-view">
      <h3>Risk Management Report</h3>
      <div className="report-content" dangerouslySetInnerHTML={{ __html: renderMarkdown(report) }} />
    </div>
  );
}