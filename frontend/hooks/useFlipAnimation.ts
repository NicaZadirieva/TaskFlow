'use client';

import { useLayoutEffect, useRef } from 'react';
import type { RefObject } from 'react';

/**
 * Smoothly shifts board cards that change position between renders (FLIP).
 * Runs only when `dependency` changes and skips motion for reduced-motion users.
 */
export function useFlipAnimation(
	containerRef: RefObject<HTMLElement | null>,
	dependency: string
): void {
	const positionsRef = useRef(new Map<number, number>());

	useLayoutEffect(() => {
		const container = containerRef.current;
		if (!container) {
			return;
		}
		const cards = Array.from(
			container.querySelectorAll<HTMLElement>('[data-card-id]')
		);
		const reducedMotion =
			window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
		const currentIds = new Set<number>();
		for (const card of cards) {
			const id = Number(card.dataset.cardId);
			const top = card.getBoundingClientRect().top;
			const previousTop = positionsRef.current.get(id);
			if (!reducedMotion && previousTop !== undefined && Math.abs(previousTop - top) > 1) {
				card.animate(
					[
						{ transform: `translateY(${previousTop - top}px)` },
						{ transform: 'translateY(0)' }
					],
					{ duration: 150, easing: 'cubic-bezier(0.4, 0, 0.2, 1)' }
				);
			}
			currentIds.add(id);
			positionsRef.current.set(id, top);
		}
		for (const id of Array.from(positionsRef.current.keys())) {
			if (!currentIds.has(id)) {
				positionsRef.current.delete(id);
			}
		}
	}, [containerRef, dependency]);
}
