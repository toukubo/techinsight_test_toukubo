import { getJson } from "@/shared/api/client";
import type { ArticleList, SearchMode, SearchResponse } from "./types";

export const PER_PAGE = 20;

export function fetchArticles(page: number): Promise<ArticleList> {
  return getJson<ArticleList>(`/articles?page=${page}&per_page=${PER_PAGE}`);
}

// At most 10 hits, the closest first. There is no paging.
export function searchArticles(
  q: string,
  mode: SearchMode,
): Promise<SearchResponse> {
  const params = new URLSearchParams({ q, mode });
  return getJson<SearchResponse>(`/search?${params}`);
}
