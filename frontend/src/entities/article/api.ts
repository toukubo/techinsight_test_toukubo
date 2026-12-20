import {
  deleteRequest,
  getJson,
  patchJson,
  postJson,
  SEARCH_BASE_URL,
} from "@/shared/api/client";
import type {
  Article,
  ArticleInput,
  ArticleList,
  Category,
  SearchMode,
  SearchResponse,
} from "./types";

export const PER_PAGE = 20;

// One page of the list, newest first. `category` null: all categories.
export function fetchArticles(
  page: number,
  category: Category | null,
): Promise<ArticleList> {
  const params = new URLSearchParams({
    page: String(page),
    per_page: String(PER_PAGE),
  });
  if (category !== null) params.set("category", category);
  return getJson<ArticleList>(`/articles?${params}`);
}

// One article with its whole body. An unknown id rejects with an ApiError 404.
export function fetchArticle(id: number): Promise<Article> {
  return getJson<Article>(`/articles/${id}`);
}

// A bad value rejects with an ApiError 422 (see `fieldErrors` of the form).
export function createArticle(input: ArticleInput): Promise<Article> {
  return postJson<Article>("/articles", input);
}

export function updateArticle(
  id: number,
  input: ArticleInput,
): Promise<Article> {
  return patchJson<Article>(`/articles/${id}`, input);
}

// An article that is already gone rejects with an ApiError 404.
export function deleteArticle(id: number): Promise<void> {
  return deleteRequest(`/articles/${id}`);
}

// At most 10 hits, the closest first. There is no paging.
export function searchArticles(
  q: string,
  mode: SearchMode,
): Promise<SearchResponse> {
  const params = new URLSearchParams({ q, mode });
  return getJson<SearchResponse>(`/search?${params}`, SEARCH_BASE_URL);
}
