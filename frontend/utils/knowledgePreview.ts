import type { Knowledge } from '@/api/types/knowledge.types';

/** Prefer the latest resolved question, otherwise show the most recent question. */
export function knowledgePreview(knowledge: Knowledge) {
	const questions = [...knowledge.questions].sort((a, b) => b.id - a.id);
	const resolved = questions.filter((question) => question.resolved).sort((a, b) => (b.resolved_at ?? '').localeCompare(a.resolved_at ?? '') || b.id - a.id);
	const question = resolved[0] ?? questions[0];
	if (!question) { return undefined }
	const answer = question.answers.find((item) => item.id === question.accepted_answer_id) ?? [...question.answers].sort((a, b) => b.id - a.id)[0];
	return { question, answer };
}
