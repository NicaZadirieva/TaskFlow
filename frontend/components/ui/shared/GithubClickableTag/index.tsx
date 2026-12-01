'use client';

import { useRouter } from 'next/navigation';
import { Tag, Tooltip } from 'antd';

import {
	GithubLabel,
	GithubLabelDefaultColor
} from '@/entities/githubLabel.interface';
import cn from 'classnames';
import styles from './index.module.css';
import { labelColors } from './utils/labelColor';

const githubThemeColor = labelColors(GithubLabelDefaultColor);

export default function GithubClickableTag({
	githubLabel
}: {
	githubLabel: GithubLabel;
}) {
	const router = useRouter();
	const openTasks = () => {
		if (githubLabel.id !== undefined) {
			router.push(`/tasks?tag=${githubLabel.id}`);
		}
	};
	return (
		<Tooltip
			key={githubLabel.id ?? githubLabel.name}
			title={githubLabel.description || undefined}
		>
			<Tag
				role={githubLabel.id !== undefined ? 'link' : undefined}
				tabIndex={githubLabel.id !== undefined ? 0 : undefined}
				onKeyDown={(event) => {
					if (event.key === 'Enter') {
						event.stopPropagation();
						openTasks();
					}
				}}
				onClick={(e) => {
					e.stopPropagation();
					openTasks();
				}}
				className={cn(styles.tag, styles.tagClickable)}
				style={{
					background: githubThemeColor.bg,
					borderColor: githubThemeColor.border,
					color: githubThemeColor.text
				}}
			>
				{githubLabel.name}
			</Tag>
		</Tooltip>
	);
}
