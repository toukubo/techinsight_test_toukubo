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

export type ArticleList = {
  items: Article[];
  total: number;
};
