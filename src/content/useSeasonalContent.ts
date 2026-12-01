import { useEffect, useState } from 'react';
import {
    getActiveSeasonalContent,
    refreshSeasonalContent,
    subscribeSeasonalContent,
    type SeasonalContent,
} from './seasonal';

export function useSeasonalContent(): SeasonalContent {
    const [content, setContent] = useState(getActiveSeasonalContent);

    useEffect(() => subscribeSeasonalContent(setContent), []);

    useEffect(() => {
        refreshSeasonalContent();
    }, []);

    return content;
}
