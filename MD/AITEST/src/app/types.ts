export type AppPhase = 'idle' | 'generating_points' | 'reviewing_points' | 'generating_cases' | 'reviewing_cases';

export interface AnalysisContext {
  description: string;
  files: { id: string; name: string; size: string; type: string }[];
  aiBackground: {
    testTypes: string[];
    platforms: string[];
    modules: string[];
  };
}

export interface TestCase {
  id: string;
  title: string;
  preconditions: string;
  steps: string;
  expected: string;
  selected: boolean;
  isEdited?: boolean;
}

export interface TestPoint {
  id: string;
  title: string;
  selected: boolean;
  isEdited?: boolean;
  cases: TestCase[];
}

export interface TestModule {
  id: string;
  title: string;
  isEdited?: boolean;
  points: TestPoint[];
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'agent';
  content: string;
  timestamp: Date;
  action?: 'view_points' | 'view_cases' | 'update_nodes';
}