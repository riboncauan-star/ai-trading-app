/**
 * Vite + React + TypeScript エントリ。
 * Streamlit 本番ホストは app.html（同一ロジック）を使用。
 * コア計算は src/lib/* がソース・オブ・トゥルース（vitest で検証）。
 */
export default function App() {
  return (
    <div className="app-shell">
      <header className="hero">
        <div className="eyebrow">Premium Trading AI / Vite Dev</div>
        <h1>AIマルチ分析</h1>
        <p>
          Vite 開発用エントリです。本番 UI は Streamlit が <code>app.html</code> を埋め込み表示します。
          判定・インジケーター・バックテストのロジックは <code>src/lib/</code> に集約されています。
        </p>
        <div className="notice">
          <code>npm run dev</code> でローカル開発、<code>npm test</code> で lib モジュールの単体テストを実行できます。
        </div>
      </header>
    </div>
  );
}
