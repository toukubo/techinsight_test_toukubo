"use client";

import { useEffect, useState } from "react";
import { searchArticles } from "@/entities/article/api";
import type { SearchMode, SearchResult } from "@/entities/article/types";
import { formatInTokyo } from "@/shared/lib/datetime";
import styles from "./ArticleSearch.module.css";

type State =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; items: SearchResult[] };

type Props = {
  q: string;
  mode: SearchMode;
  // A click on a hit: the parent opens the detail view.
  onSelect: (id: number) => void;
};

// The parent gives this component a `key` made of `q`, `mode` and a counter,
// so a new search, and the same search run again, start from the state
// "loading".
export function SearchResults({ q, mode, onSelect }: Props) {
  const [state, setState] = useState<State>({ status: "loading" });

  useEffect(() => {
    let cancelled = false;
    searchArticles(q, mode)
      .then((data) => {
        if (!cancelled) setState({ status: "ready", items: data.items });
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setState({
            status: "error",
            message: error instanceof Error ? error.message : String(error),
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [q, mode]);

  if (state.status === "loading") return <p>検索中…</p>;
  if (state.status === "error") {
    return (
      <p className={styles.error}>検索できませんでした（{state.message}）</p>
    );
  }
  if (state.items.length === 0) return <p>該当する記事はありません</p>;

  return (
    <>
      <p>
        「{q}」の検索結果: 上位 {state.items.length} 件
      </p>
      <ol className={styles.results}>
        {state.items.map((item) => (
          <li key={item.id} className={styles.result}>
            <h2 className={styles.title}>
              <button
                type="button"
                className={styles.open}
                onClick={() => onSelect(item.id)}
              >
                {item.title}
              </button>
            </h2>
            <p className={styles.meta}>
              {item.author}・{item.category}・{formatInTokyo(item.published_at)}
            </p>
            <p className={styles.snippet}>
              {item.snippet}
              {item.snippet.length >= 200 && "…"}
            </p>
          </li>
        ))}
      </ol>
    </>
  );
}
