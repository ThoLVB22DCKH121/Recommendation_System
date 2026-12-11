import type { Product } from '../products/types';

export type RecommendationModel = 'lightgcn' | 'sasrectext' | 'gru4rec';
export const modelLabels: Record<RecommendationModel, string> = { lightgcn: 'LightGCN', sasrectext: 'SASRecText', gru4rec: 'GRU4Rec-style' };

export interface RecommendationPage {
  items: Product[];
  strategy: RecommendationModel | null;
  reason: 'known_user' | 'guest' | 'unknown_user';
  has_more: boolean;
}

/** Đầu vào: tên model từ URL/lưu trữ. Đầu ra: model hợp lệ hoặc LightGCN mặc định. */
export function parseRecommendationModel(value: string | null): RecommendationModel {
  return value === 'sasrectext' || value === 'gru4rec' ? value : 'lightgcn';
}
