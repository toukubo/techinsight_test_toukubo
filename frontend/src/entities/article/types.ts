export const CATEGORIES = ["AI/ML", "Backend", "Frontend", "DevOps"] as const;
export type Category = (typeof CATEGORIES)[number];

export type Article = {
  id: number;
  title: string;
  content: string;
  author: string;
  category: Category;
  published_at: string;
};

// What the form sends. There is no `published_at`: the server sets it on a
// new article and never changes it on an edit.
export type ArticleInput = Pick<
  Article,
  "title" | "content" | "author" | "category"
>;

export const SEARCH_MODES = ["semantic", "keyword"] as const;
export type SearchMode = (typeof SEARCH_MODES)[number];

// One search hit. `score` only orders the hits; the screen does not show it.
export type SearchResult = {
  id: number;
  title: string;
  author: string;
  category: Category;
  published_at: string;
  // The first 200 characters of the body.
  snippet: string;
  score: number;
};

export type SearchResponse = {
  items: SearchResult[];
};

export type ArticleList = {
  items: Article[];
  total: number;
};
