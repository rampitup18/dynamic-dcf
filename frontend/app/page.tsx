'use client';

import { useRouter } from 'next/navigation';
import { useState } from 'react';

const QUICK_TICKERS = ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA', 'NVDA', 'META'];

export default function Home() {
  const router = useRouter();
  const [ticker, setTicker] = useState('');

  const go = (t: string) => {
    const clean = t.trim().toUpperCase();
    if (clean) router.push(`/dashboard/${clean}`);
  };

  return (
    <main className="min-h-screen flex flex-col items-center justify-center px-4" style={{ background: 'var(--bg)' }}>
      <div className="w-full max-w-xl text-center">
        {/* Logo */}
        <div className="mb-2">
          <span className="text-4xl font-bold tracking-tight text-white">Dynamic</span>
          <span className="text-4xl font-bold tracking-tight text-blue-400"> DCF</span>
        </div>
        <p className="text-gray-400 mb-10 text-sm">
          AI-powered valuations that update in real time
        </p>

        {/* Search */}
        <div className="flex gap-2">
          <input
            type="text"
            value={ticker}
            onChange={(e) => setTicker(e.target.value.toUpperCase())}
            onKeyDown={(e) => e.key === 'Enter' && go(ticker)}
            placeholder="Enter a ticker — AAPL, MSFT..."
            className="flex-1 px-4 py-3 rounded-lg text-white placeholder-gray-500 text-sm outline-none focus:ring-2 focus:ring-blue-500"
            style={{ background: 'var(--card)', border: '1px solid var(--border)' }}
          />
          <button
            onClick={() => go(ticker)}
            className="px-5 py-3 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-medium transition-colors"
          >
            Analyze
          </button>
        </div>

        {/* Quick picks */}
        <div className="mt-6 flex flex-wrap justify-center gap-2">
          {QUICK_TICKERS.map((t) => (
            <button
              key={t}
              onClick={() => go(t)}
              className="px-3 py-1.5 rounded-md text-xs font-mono text-gray-300 hover:text-white hover:bg-gray-700 transition-colors"
              style={{ background: 'var(--card)', border: '1px solid var(--border)' }}
            >
              {t}
            </button>
          ))}
        </div>

        <p className="mt-10 text-xs text-gray-600">
          No API keys configured? The app runs on sample data so you can explore the model.
        </p>
      </div>
    </main>
  );
}
