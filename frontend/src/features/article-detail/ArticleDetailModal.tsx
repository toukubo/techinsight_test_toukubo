"use client";

import { useEffect, useState } from "react";
import { deleteArticle, fetchArticle } from "@/entities/article/api";
import type { Article } from "@/entities/article/types";
import { ApiError } from "@/shared/api/client";
import { formatInTokyo } from "@/shared/lib/datetime";
import { Modal } from "@/shared/ui/Modal";
import styles from "./ArticleDetailModal.module.css";

type State =
  | { status: "loading" }
  // The article was deleted after the list or the search results were read.
  | { status: "gone" }
  | { status: "error"; message: string }
  | { status: "ready"; article: Article };

type Props = {
  articleId: number;
  // The parent opens the form with this article.
  onEdit: (article: Article) => void;
  // Called after the article was deleted: the parent reads the list again.
  onDeleted: () => void;
  onClose: () => void;
};

// The parent gives this component a `key` made of the id, so another article
// starts from the state "loading".
export function ArticleDetailModal({
  articleId,
  onEdit,
  onDeleted,
  onClose,
}: Props) {
  const [state, setState] = useState<State>({ status: "loading" });
  // The delete button asks once: "idle" → "asking" → "deleting".
  const [removal, setRemoval] = useState<"idle" | "asking" | "deleting">("idle");
  const [removalError, setRemovalError] = useState("");

  const remove = async () => {
    setRemoval("deleting");
    setRemovalError("");
    try {
      await deleteArticle(articleId);
      onDeleted();
    } catch (error: unknown) {
      // Someone else deleted it first: the result is the one that was asked for.
      if (error instanceof ApiError && error.status === 404) {
        onDeleted();
        return;
      }
      setRemoval("idle");
      setRemovalError(error instanceof Error ? error.message : String(error));
    }
  };

  useEffect(() => {
    let cancelled = false;
    fetchArticle(articleId)
      .then((article) => {
        if (!cancelled) setState({ status: "ready", article });
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        if (error instanceof ApiError && error.status === 404) {
          setState({ status: "gone" });
        } else {
          setState({
            status: "error",
            message: error instanceof Error ? error.message : String(error),
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [articleId]);

  return (
    <Modal labelledBy="article-detail-title" onClose={onClose}>
      {state.status === "loading" && <p>読み込み中…</p>}
      {state.status === "gone" && <p>この記事は削除されました</p>}
      {state.status === "error" && (
        <p className={styles.error}>
          記事を取得できませんでした（{state.message}）
        </p>
      )}
      {state.status === "ready" && (
        <article>
          <h2 id="article-detail-title" className={styles.title}>
            {state.article.title}
          </h2>
          <dl className={styles.fields}>
            <dt>著者</dt>
            <dd>{state.article.author}</dd>
            <dt>カテゴリ</dt>
            <dd>{state.article.category}</dd>
            <dt>公開日時</dt>
            <dd>{formatInTokyo(state.article.published_at)}</dd>
          </dl>
          <p className={styles.content}>{state.article.content}</p>
        </article>
      )}
      {removalError !== "" && (
        <p className={styles.error}>削除できませんでした（{removalError}）</p>
      )}
      {removal === "idle" ? (
        <div className={styles.actions}>
          {state.status === "ready" && (
            <>
              <button
                type="button"
                className={styles.danger}
                onClick={() => setRemoval("asking")}
              >
                削除
              </button>
              <button type="button" onClick={() => onEdit(state.article)}>
                編集
              </button>
            </>
          )}
          <button type="button" onClick={onClose}>
            閉じる
          </button>
        </div>
      ) : (
        <div className={styles.actions} role="alertdialog" aria-label="削除の確認">
          <p className={styles.question}>この記事を削除しますか？元に戻せません。</p>
          <button
            type="button"
            onClick={() => setRemoval("idle")}
            disabled={removal === "deleting"}
          >
            やめる
          </button>
          <button
            type="button"
            className={styles.danger}
            onClick={() => void remove()}
            disabled={removal === "deleting"}
          >
            {removal === "deleting" ? "削除中…" : "削除する"}
          </button>
        </div>
      )}
    </Modal>
  );
}
