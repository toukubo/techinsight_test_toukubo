"use client";

import { useEffect, useState } from "react";
import { PER_PAGE, fetchArticles } from "@/entities/article/api";
import { CATEGORIES } from "@/entities/article/types";
import type {
  Article,
  ArticleList,
  Category,
  SearchMode,
} from "@/entities/article/types";
import { ArticleDetailModal } from "@/features/article-detail/ArticleDetailModal";
import { ArticleFormModal } from "@/features/article-form/ArticleFormModal";
import { SearchBox } from "@/features/article-search/SearchBox";
import { SearchResults } from "@/features/article-search/SearchResults";
import { formatInTokyo } from "@/shared/lib/datetime";
import styles from "./ArticleListView.module.css";

type State =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; data: ArticleList };

// The form: closed, open for a new article, or open for an edit.
type Form = null | { article?: Article };

const SAVED = "保存しました。数秒後に検索へ反映されます";

export function ArticleListView() {
  const [page, setPage] = useState(1);
  // The category filter of the list. null: all categories.
  const [category, setCategory] = useState<Category | null>(null);
  const [state, setState] = useState<State>({ status: "loading" });
  // The search text that was sent. Empty: the list is shown.
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState<SearchMode>("semantic");
  // The article in the detail view. null: the detail view is closed.
  const [openId, setOpenId] = useState<number | null>(null);
  const [form, setForm] = useState<Form>(null);
  // The fixed line after a save. Empty: no line.
  const [notice, setNotice] = useState("");
  // Counted up to read the same page of the list again.
  const [reload, setReload] = useState(0);
  // Counted up to run the search on the screen again: a submit of the same
  // text, a save, a delete.
  const [searchRun, setSearchRun] = useState(0);

  useEffect(() => {
    let cancelled = false;
    fetchArticles(page, category)
      .then((data) => {
        if (cancelled) return;
        // The last article of the last page was deleted: go to the new last page.
        if (data.items.length === 0 && data.total > 0) {
          setPage(Math.ceil(data.total / PER_PAGE));
          return;
        }
        setState({ status: "ready", data });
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
  }, [page, category, reload]);

  const goTo = (next: number) => {
    setState({ status: "loading" });
    setPage(next);
  };

  // A change of the filter goes back to page 1.
  const filterBy = (next: Category | null) => {
    setState({ status: "loading" });
    setCategory(next);
    setPage(1);
  };

  // After a save the list is read again. A new article is on page 1 of all
  // categories, so the filter is taken off for it.
  const onSaved = (isNew: boolean) => {
    setForm(null);
    setNotice(SAVED);
    setState({ status: "loading" });
    if (isNew) {
      setPage(1);
      setCategory(null);
    }
    setReload((count) => count + 1);
    setSearchRun((count) => count + 1);
  };

  // After a delete the detail view closes. The list and the search results
  // on the screen are read again.
  const onDeleted = () => {
    setOpenId(null);
    setNotice("");
    setState({ status: "loading" });
    setReload((count) => count + 1);
    setSearchRun((count) => count + 1);
  };

  const onSearch = (text: string) => {
    setQuery(text);
    setSearchRun((count) => count + 1);
  };

  const total = state.status === "ready" ? state.data.total : 0;
  const lastPage = Math.max(1, Math.ceil(total / PER_PAGE));

  return (
    <main className={styles.main}>
      <header className={styles.header}>
        <h1>TechInsight</h1>
        <button
          type="button"
          onClick={() => {
            setNotice("");
            setForm({});
          }}
        >
          記事を投稿
        </button>
      </header>

      {notice !== "" && (
        <p className={styles.notice} role="status">
          {notice}
        </p>
      )}

      <SearchBox mode={mode} onSearch={onSearch} onModeChange={setMode} />

      {query !== "" && (
        <SearchResults
          key={`${mode}:${query}:${searchRun}`}
          q={query}
          mode={mode}
          onSelect={setOpenId}
        />
      )}

      {query === "" && (
        <label className={styles.filter}>
          カテゴリ
          <select
            value={category ?? ""}
            onChange={(event) =>
              filterBy(
                CATEGORIES.find((value) => value === event.target.value) ??
                  null,
              )
            }
          >
            <option value="">すべて</option>
            {CATEGORIES.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
      )}

      {query === "" && state.status === "loading" && <p>読み込み中…</p>}
      {query === "" && state.status === "error" && (
        <p className={styles.error}>
          記事を取得できませんでした（{state.message}）
        </p>
      )}

      {query === "" && state.status === "ready" && (
        <>
          <p>全 {total} 件</p>
          {total === 0 && <p>該当する記事はありません</p>}
          <table className={styles.table}>
            <thead>
              <tr>
                <th>タイトル</th>
                <th>著者</th>
                <th>カテゴリ</th>
                <th>公開日時</th>
              </tr>
            </thead>
            <tbody>
              {state.data.items.map((article) => (
                <tr key={article.id}>
                  <td>
                    <button
                      type="button"
                      className={styles.open}
                      onClick={() => setOpenId(article.id)}
                    >
                      {article.title}
                    </button>
                  </td>
                  <td>{article.author}</td>
                  <td>{article.category}</td>
                  <td className={styles.time}>
                    {formatInTokyo(article.published_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <nav className={styles.pager} aria-label="ページ送り">
            <button
              type="button"
              onClick={() => goTo(page - 1)}
              disabled={page <= 1}
            >
              前へ
            </button>
            <span aria-current="page">
              {page} / {lastPage} ページ
            </span>
            <button
              type="button"
              onClick={() => goTo(page + 1)}
              disabled={page >= lastPage}
            >
              次へ
            </button>
          </nav>
        </>
      )}

      {openId !== null && (
        <ArticleDetailModal
          key={openId}
          articleId={openId}
          onEdit={(article) => {
            setOpenId(null);
            setNotice("");
            setForm({ article });
          }}
          onDeleted={onDeleted}
          onClose={() => setOpenId(null)}
        />
      )}

      {form !== null && (
        <ArticleFormModal
          article={form.article}
          onSaved={() => onSaved(form.article === undefined)}
          onClose={() => setForm(null)}
        />
      )}
    </main>
  );
}
