import { getJson } from "@/shared/api/client";
import type { ArticleList } from "./types";

export const PER_PAGE = 20;

export function fetchArticles(page: number): Promise<ArticleList> {
  return getJson<ArticleList>(`/articles?page=${page}&per_page=${PER_PAGE}`);
}
