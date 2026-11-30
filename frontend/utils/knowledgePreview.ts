import type { Knowledge } from '@/api/types/knowledge.types';

/** Indicate knowledge with an answered question still requiring an explicit decision, regardless of author. */
export function awaitsKnowledgeResolution(knowledge: Knowledge): boolean {
	return knowledge.questions.some((question) => !question.resolved && question.answers.length > 0);
}

/** Prefer the latest answer awaiting a decision, otherwise show the latest question and its accepted/latest answer. */
export function knowledgePreview(knowledge: Knowledge) {
	const questions = [...knowledge.questions].sort((a, b) => b.id - a.id);
	const question = questions.find((item) => !item.resolved && item.answers.length > 0) ?? questions[0];
	if (!question) { return undefined }
	const answer = question.answers.find((item) => item.id === question.accepted_answer_id) ?? [...question.answers].sort((a, b) => b.id - a.id)[0];
	return { question, answer };
}
