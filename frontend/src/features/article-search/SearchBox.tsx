"use client";

import { useState } from "react";
import { SEARCH_MODES } from "@/entities/article/types";
import type { SearchMode } from "@/entities/article/types";
import styles from "./ArticleSearch.module.css";

const MODE_LABELS: Record<SearchMode, string> = {
  semantic: "セマンティック",
  keyword: "キーワード（英語）",
};

type Props = {
  mode: SearchMode;
  // An empty text means "show the list again".
  onSearch: (q: string) => void;
  onModeChange: (mode: SearchMode) => void;
};

export function SearchBox({ mode, onSearch, onModeChange }: Props) {
  const [text, setText] = useState("");

  return (
    <form
      className={styles.form}
      role="search"
      onSubmit={(event) => {
        event.preventDefault();
        onSearch(text.trim());
      }}
    >
      <input
        className={styles.input}
        type="search"
        aria-label="検索語"
        placeholder="記事を検索"
        value={text}
        onChange={(event) => {
          setText(event.target.value);
          // Clearing the box shows the list again, without a submit.
          if (event.target.value.trim() === "") onSearch("");
        }}
      />
      <button type="submit">検索</button>
      <fieldset className={styles.modes}>
        <legend className={styles.legend}>検索方法</legend>
        {SEARCH_MODES.map((value) => (
          <label key={value}>
            <input
              type="radio"
              name="mode"
              value={value}
              checked={mode === value}
              onChange={() => onModeChange(value)}
            />
            {MODE_LABELS[value]}
          </label>
        ))}
      </fieldset>
    </form>
  );
}
