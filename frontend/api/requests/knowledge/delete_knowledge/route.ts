import { NextRequest } from 'next/server';
import getBackendUrl from '@/utils/getBackendUrl';

export async function DELETE(
	req: NextRequest,
	ctx: { params: { projectId: string; knowledgeId: string } }
) {
	const { projectId, knowledgeId } = ctx.params;
	const res = await fetch(
		`${getBackendUrl()}/project/${projectId}/knowledge/${knowledgeId}`,
		{
			method: 'DELETE',
			headers: { cookie: req.headers.get('cookie') ?? '' },
			redirect: 'manual'
		}
	);

	// 204 без тела — вернуть пустой Response
	if (res.status === 204) {
		return new Response(null, { status: 204 });
	}

	const body = await res.text();
	return new Response(body, {
		status: res.status,
		headers: { 'content-type': res.headers.get('content-type') ?? 'application/json' }
	});
}