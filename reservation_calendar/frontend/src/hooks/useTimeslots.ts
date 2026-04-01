import { useQuery } from '@tanstack/react-query';
import { httpClient } from '~/libs/httpClient';
import { ITimeSlot } from '~/types/timeslot';
import { snakeToCamel } from '~/libs/utils';

export function useTimeslots(hostname: string, date: Date | null, simId?: number) {
    return useQuery<ITimeSlot[]>({
        queryKey: ['timeslots', hostname, date?.toISOString(), simId],
        queryFn: async () => {
            if (!date) throw new Error("Date is required");

            const year = date.getFullYear();
            const month = date.getMonth() + 1;

            const url = simId
                ? `/simulators/${simId}/timeslots`
                : `/time-slots/${hostname}?year=${year}&month=${month}`;
            const data = await httpClient<any[]>(url);
            return snakeToCamel(data) as ITimeSlot[];
           
        },
        enabled: !!date,
    });
} 
