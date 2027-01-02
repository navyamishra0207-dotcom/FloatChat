/** The float mascot: an Argo float drawn as a friendly capsule. */
export function Float({ size = 40, className = "" }: { size?: number; className?: string }) {
  return (
    <svg className={className} width={size} height={(size * 110) / 80} viewBox="0 0 80 110" role="img" aria-label="FloatChat float">
      <line x1="40" y1="8" x2="40" y2="24" stroke="#fff" strokeWidth="3" strokeLinecap="round" />
      <circle cx="40" cy="8" r="6" fill="#cfe6ff" stroke="#fff" strokeWidth="3" />
      <rect x="15" y="22" width="50" height="78" rx="25" fill="#b6dcff" stroke="#fff" strokeWidth="4" />
      <circle cx="31" cy="54" r="7.5" fill="#0d2a5c" /><circle cx="49" cy="54" r="7.5" fill="#0d2a5c" />
      <circle cx="33.5" cy="51.5" r="2.5" fill="#fff" /><circle cx="51.5" cy="51.5" r="2.5" fill="#fff" />
      <ellipse cx="24" cy="66" rx="5" ry="3.4" fill="#ffa6b8" opacity=".85" /><ellipse cx="56" cy="66" rx="5" ry="3.4" fill="#ffa6b8" opacity=".85" />
      <path d="M33 66.5q7 6 14 0" fill="none" stroke="#0d2a5c" strokeWidth="2.6" strokeLinecap="round" />
      <rect x="20" y="82" width="40" height="8" rx="4" fill="#e9f5ff" />
    </svg>
  );
}
