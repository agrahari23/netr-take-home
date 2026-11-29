import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

// "~26% to ~30%" means "about", so a single ~ must not cross text out.
const PLUGINS = [[remarkGfm, { singleTilde: false }]]

// Model output isn't trusted. react-markdown never runs HTML (it's shown as text). Links and images are turned
// off too: a link could lead anywhere, and an image would contact another server as soon as it appeared.
// Link text stays; images disappear.
const BLOCKED = ['a', 'img']

// A cell that is just a figure ("26%", "down 3 pts", "₹1,299") is kept on one line, so it never splits.
const FIGURE = /^(?:(?:up|down|about)\s)?[~+\-−₹]?\s?\d[\d,.]*\s?(?:%|pts?|days?)?$/i
const isFigure = (children) => typeof children === 'string' && FIGURE.test(children.trim())

const Heading = ({ children }) => <p className="font-semibold">{children}</p>

const COMPONENTS = {
  // Chat-sized headings, so an answer never competes with the page's own.
  h1: Heading, h2: Heading, h3: Heading, h4: Heading, h5: Heading, h6: Heading,
  // pre-line keeps the model's single line breaks, which Markdown would join together.
  p: ({ children }) => <p className="whitespace-pre-line">{children}</p>,
  strong: ({ children }) => <strong className="font-semibold">{children}</strong>,
  ul: ({ children }) => <ul className="list-disc space-y-1 pl-5 marker:text-ink-2">{children}</ul>,
  ol: ({ children, start }) => <ol start={start} className="list-decimal space-y-1 pl-5 marker:text-ink-2">{children}</ol>,
  blockquote: ({ children }) => <blockquote className="border-l-2 border-axis pl-3 text-ink-2">{children}</blockquote>,
  hr: () => <hr className="border-line" />,
  pre: ({ children }) => <pre className="overflow-x-auto rounded-lg bg-wash p-3 text-sm">{children}</pre>,
  code: ({ children }) => <code className="rounded bg-wash px-1 text-[0.9em]">{children}</code>,
  // A wide table scrolls inside its own box (also with the keyboard), never the whole page.
  table: ({ children }) => (
    <div role="region" aria-label="Table" tabIndex={0} className="max-w-full overflow-x-auto rounded-lg border border-line">
      <table className="tnum w-full border-collapse text-sm">{children}</table>
    </div>
  ),
  thead: ({ children }) => <thead className="bg-wash text-left">{children}</thead>,
  tr: ({ children }) => <tr className="border-t border-line first:border-t-0">{children}</tr>,
  th: ({ children, style }) => <th scope="col" style={style} className="whitespace-nowrap px-3 py-2 font-semibold">{children}</th>,
  td: ({ children, style }) => (
    <td style={style} className={`px-3 py-2 align-top ${isFigure(children) ? 'whitespace-nowrap' : 'min-w-28'}`}>{children}</td>
  ),
}

/** A model answer as formatted text, lists and tables. Loaded only when the first answer arrives. */
export default function Markdown({ text }) {
  return (
    <div className="space-y-3 break-words">
      <ReactMarkdown remarkPlugins={PLUGINS} disallowedElements={BLOCKED} unwrapDisallowed components={COMPONENTS}>
        {text}
      </ReactMarkdown>
    </div>
  )
}
