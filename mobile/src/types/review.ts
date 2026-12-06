import { ReviewAspect, ReviewSentiment, ReviewAnalysisResult } from './api';

export interface AggregatedAspectInsight {
  aspect: ReviewAspect;
  positiveCount: number;
  negativeCount: number;
  neutralCount: number;
  summarySentiment: ReviewSentiment;
  representativeQuotes: string[];
  latestObservationDate: string | null;
}

export interface ReviewState {
  insights: AggregatedAspectInsight[];
  rawResults: ReviewAnalysisResult[];
  isLoading: boolean;
  error: string | null;
  locationId: string;
}
