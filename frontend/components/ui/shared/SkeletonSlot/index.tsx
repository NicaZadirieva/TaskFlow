'use client';

import { Skeleton } from 'antd';
import type { ReactNode } from 'react';
import styles from './index.module.css';

/** Keeps a control's dimensions while displaying its loading placeholder. */
export default function SkeletonSlot({ children, loading, kind = 'button' }: {
	children: ReactNode;
	loading: boolean;
	kind?: 'button' | 'input' | 'segmented' | 'pagination';
}) {
	return (
		<div className={styles.slot}>
			<div className={styles.content} data-loading={loading} aria-hidden={loading} inert={loading}>
				{children}
			</div>
			{loading && (
				<div className={styles.placeholder} aria-hidden="true">
					{kind === 'input' && <Skeleton.Input active />}
					{kind === 'button' && <Skeleton.Button active block />}
					{kind === 'segmented' && <><Skeleton.Button active block /><Skeleton.Button active block /><Skeleton.Button active block /></>}
					{kind === 'pagination' && <><Skeleton.Button active block /><Skeleton.Button active block /><Skeleton.Button active block /><Skeleton.Button active block /></>}
				</div>
			)}
		</div>
	);
}
