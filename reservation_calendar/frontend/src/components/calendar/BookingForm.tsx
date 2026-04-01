import React, { useEffect, useRef } from 'react';
import { useCreateBooking } from '~/hooks/useCreateBooking';
import { ICalendar } from '~/types/event';
import { Button } from '../button';

interface BookingFormProps {
    calendar: ICalendar;
    slug: string;
    simId?: number;
    timeSlotId: number;
    when: Date;
    onBack: () => void;
    onCreated: () => void;
}

export default function BookingForm({ calendar, slug, simId, timeSlotId, when, onBack, onCreated }: BookingFormProps) {
    const createBookingMutation = useCreateBooking(slug, when.getFullYear(), when.getMonth() + 1, simId);
    const topicRef = useRef<HTMLSelectElement>(null);
    const descriptionRef = useRef<HTMLTextAreaElement>(null);

    const handleSubmit = (event: React.FormEvent) => {
        event.preventDefault();
        createBookingMutation.mutate({
            timeSlotId,
            topic: topicRef.current?.value ?? '',
            description: descriptionRef.current?.value ?? '',
            when: `${when.getFullYear()}-${String(when.getMonth() + 1).padStart(2, '0')}-${String(when.getDate()).padStart(2, '0')}`,
        });
    };

    useEffect(() => {
        if (createBookingMutation.isSuccess) {
            onCreated();
        }
    }, [createBookingMutation.isSuccess, onCreated]);

    return (
        <form onSubmit={handleSubmit} className="w-full flex flex-col">
            <div className="space-y-6">
                <div className="space-y-2">
                    <label htmlFor="topic" className="block text-sm font-medium text-gray-700">주제</label>
                    <select
                        ref={topicRef}
                        id="topic"
                        className="w-full border border-gray-200 rounded-lg px-4 py-3 text-gray-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-all"
                    >
                        {calendar.topics.map((topic) => <option key={topic} value={topic}>{topic}</option>)}
                    </select>
                </div>
                <div className="space-y-2">
                    <label htmlFor="description" className="block text-sm font-medium text-gray-700">설명</label>
                    <textarea
                        ref={descriptionRef}
                        id="description"
                        rows={4}
                        className="w-full border border-gray-200 rounded-lg px-4 py-3 text-gray-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-all resize-none"
                        placeholder="예약에 대한 간단한 설명을 적어주세요."
                    />
                </div>
                
                {createBookingMutation.isError && (
                    <div className="p-3 bg-red-50 text-red-600 text-sm rounded-md">
                        {createBookingMutation.error.message}
                    </div>
                )}
                {createBookingMutation.isSuccess && (
                    <div className="p-3 bg-green-50 text-green-600 text-sm rounded-md">
                        예약이 성공적으로 접수되었습니다!
                    </div>
                )}
            </div>

            <div className="mt-24 pt-8 pb-4">
                <Button 
                    variant='primary' 
                    type="submit" 
                    disabled={createBookingMutation.isPending} 
                    className='w-full py-3 rounded-lg font-bold text-lg shadow-md hover:shadow-lg transition-all'
                >
                    {createBookingMutation.isPending ? '예약 처리 중...' : '예약 확정하기'}
                </Button>
            </div>
        </form>
    );
}