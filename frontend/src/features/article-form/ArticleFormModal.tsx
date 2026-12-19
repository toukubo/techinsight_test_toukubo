"use client";

import { useState } from "react";
import { createArticle, updateArticle } from "@/entities/article/api";
import { CATEGORIES } from "@/entities/article/types";
import type { Article, ArticleInput } from "@/entities/article/types";
import { ApiError } from "@/shared/api/client";
import { Modal } from "@/shared/ui/Modal";
import styles from "./ArticleFormModal.module.css";

type Field = keyof ArticleInput;
type FieldErrors = Partial<Record<Field, string>>;

const FIELDS: readonly Field[] = ["title", "content", "author", "category"];

// The 422 body of FastAPI: `{ detail: [{ loc: ["body", "title"], msg }] }`.
// Returns the message of each field of the form that the API refused.
function fieldErrors(body: unknown): FieldErrors {
  const errors: FieldErrors = {};
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (!Array.isArray(detail)) return errors;
  for (const item of detail as { loc?: unknown[]; msg?: unknown }[]) {
    const name = item.loc?.[1];
    const field = FIELDS.find((f) => f === name);
    if (field && typeof item.msg === "string") errors[field] = item.msg;
  }
  return errors;
}

type Props = {
  // The article to edit. Left out: the form makes a new article.
  article?: Article;
  onSaved: (article: Article) => void;
  onClose: () => void;
};

// One form for a new article and for an edit. It has no date-time field.
export function ArticleFormModal({ article, onSaved, onClose }: Props) {
  const [input, setInput] = useState<ArticleInput>({
    title: article?.title ?? "",
    content: article?.content ?? "",
    author: article?.author ?? "",
    category: article?.category ?? CATEGORIES[0],
  });
  const [errors, setErrors] = useState<FieldErrors>({});
  // An error that belongs to no field (the network, a 404, a 500).
  const [failure, setFailure] = useState("");
  const [saving, setSaving] = useState(false);

  const set = (field: Field, value: string) =>
    setInput((current) => ({ ...current, [field]: value }));

  const submit = async () => {
    setSaving(true);
    setErrors({});
    setFailure("");
    try {
      const saved = article
        ? await updateArticle(article.id, input)
        : await createArticle(input);
      onSaved(saved);
    } catch (error: unknown) {
      setSaving(false);
      if (error instanceof ApiError && error.status === 422) {
        const found = fieldErrors(error.body);
        setErrors(found);
        if (Object.keys(found).length === 0) setFailure(error.message);
      } else if (error instanceof ApiError && error.status === 404) {
        setFailure("この記事は削除されました");
      } else {
        setFailure(error instanceof Error ? error.message : String(error));
      }
    }
  };

  const errorOf = (field: Field) =>
    errors[field] && (
      <p id={`article-form-${field}-error`} className={styles.error}>
        {errors[field]}
      </p>
    );
  const describedBy = (field: Field) =>
    errors[field] ? `article-form-${field}-error` : undefined;

  return (
    <Modal labelledBy="article-form-title" onClose={onClose}>
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          void submit();
        }}
      >
        <h2 id="article-form-title" className={styles.heading}>
          {article ? "記事を編集" : "記事を投稿"}
        </h2>

        <label className={styles.field}>
          タイトル
          <input
            type="text"
            required
            value={input.title}
            aria-invalid={errors.title !== undefined}
            aria-describedby={describedBy("title")}
            onChange={(event) => set("title", event.target.value)}
          />
          {errorOf("title")}
        </label>

        <label className={styles.field}>
          本文
          <textarea
            required
            rows={10}
            value={input.content}
            aria-invalid={errors.content !== undefined}
            aria-describedby={describedBy("content")}
            onChange={(event) => set("content", event.target.value)}
          />
          {errorOf("content")}
        </label>

        <label className={styles.field}>
          著者
          <input
            type="text"
            required
            value={input.author}
            aria-invalid={errors.author !== undefined}
            aria-describedby={describedBy("author")}
            onChange={(event) => set("author", event.target.value)}
          />
          {errorOf("author")}
        </label>

        <label className={styles.field}>
          カテゴリ
          <select
            value={input.category}
            aria-invalid={errors.category !== undefined}
            aria-describedby={describedBy("category")}
            onChange={(event) => set("category", event.target.value)}
          >
            {CATEGORIES.map((category) => (
              <option key={category} value={category}>
                {category}
              </option>
            ))}
          </select>
          {errorOf("category")}
        </label>

        {failure !== "" && (
          <p className={styles.error}>保存できませんでした（{failure}）</p>
        )}

        <div className={styles.actions}>
          <button type="button" onClick={onClose} disabled={saving}>
            キャンセル
          </button>
          <button type="submit" disabled={saving}>
            {saving ? "保存中…" : "保存"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
