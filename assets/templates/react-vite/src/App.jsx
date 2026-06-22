import { useState } from "react";

export default function App() {
  const [count, setCount] = useState(0);
  return (
    <main style={{ fontFamily: "system-ui, sans-serif", textAlign: "center", padding: "3rem" }}>
      <h1>Hello from Sites + React</h1>
      <p>Edit <code>src/App.jsx</code> and re-run <code>write-files</code> to update.</p>
      <button onClick={() => setCount((c) => c + 1)}>count is {count}</button>
    </main>
  );
}
