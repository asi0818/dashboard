import { Suspense } from 'react';
import { Link } from "@tanstack/react-router";
import clsx from "clsx";

import { Button } from "~/components/button";
import { useAuth } from "~/hooks/useAuth";
import { checkAvailableBookingDate } from "~/libs/utils";
import { IBooking, ICalendarEvent } from "~/types/booking";
import { ITimeSlot } from "~/types/timeslot";

// Helper function to expand a time slot range into individual slots based on duration
function expandTimeSlots(timeslots: ITimeSlot[], duration: number): ITimeSlot[] {
    const expanded: ITimeSlot[] = [];
    
    for (const slot of timeslots) {
        const [startHour, startMinute] = slot.startTime.split(":").map(Number);
        const [endHour, endMinute] = slot.endTime.split(":").map(Number);
        
        let currentMinutes = startHour * 60 + startMinute;
        const endMinutes = endHour * 60 + endMinute;
        
        while (currentMinutes + duration <= endMinutes) {
            const slotStartHour = Math.floor(currentMinutes / 60);
            const slotStartMin = currentMinutes % 60;
            const slotEndMin = currentMinutes + duration;
            const slotEndHour = Math.floor(slotEndMin / 60);
            const slotEndMinute = slotEndMin % 60;
            
            expanded.push({
                id: slot.id,
                startTime: `${String(slotStartHour).padStart(2, '0')}:${String(slotStartMin).padStart(2, '0')}` as `${number}:${number}`,
                endTime: `${String(slotEndHour).padStart(2, '0')}:${String(slotEndMinute).padStart(2, '0')}` as `${number}:${number}`,
                weekdays: slot.weekdays,
            });
            
            currentMinutes += duration;
        }
    }
    
    return expanded;
}

interface TimeslotsProps {
    baseDate: Date | null;
    timeslots: ITimeSlot[];
    bookings: Array<IBooking | ICalendarEvent>;
    onSelectTimeslot: (timeslot: ITimeSlot) => void;
    duration?: number;
}

export default function Timeslots({ baseDate, timeslots, bookings, onSelectTimeslot, duration = 60 }: TimeslotsProps) {
    // Expand time slot ranges into individual slots based on duration
    const expandedTimeslots = expandTimeSlots(timeslots, duration);
    const { data: user } = useAuth();

    const now = baseDate ?? new Date();
    const weekday = now.getDay() === 0 ? 6 : now.getDay() - 1;
    const isAvailable = checkAvailableBookingDate(now, timeslots, bookings, now.getFullYear(), now.getMonth() + 1, now.getDate(), weekday);

    const formattedDate = new Intl.DateTimeFormat('en-US', {
        weekday: 'long',
        month: 'long',
        day: 'numeric'
    }).format(now);

    return <Suspense fallback={<div className="text-gray-500 italic">Loading timeslots...</div>}>
        <div className="flex flex-col gap-6 items-start justify-start w-full">
            <h3 className="text-xl font-medium text-gray-900 mb-2">{formattedDate}</h3>
            
            {!user && (
                <div
                    role="status"
                    role-label="no-date"
                    className="space-y-4 w-full text-center md:text-left">
                    <p className="text-gray-600">예약 일자를 먼저 선택해 주세요.</p>
                    <Link
                        to="/login"
                        className="block w-full border border-blue-100 font-semibold rounded-xl py-4 text-center bg-primary text-white hover:bg-blue-600 transition-colors">
                        로그인 후 예약하기
                    </Link>
                </div>
            )}

            {!!user && (expandedTimeslots.length === 0 || !isAvailable) && (
                <div role="status" role-label="no-timeslots" className="w-full text-center py-8 bg-gray-50 rounded-xl border border-dashed border-gray-300">
                    <p className="text-gray-500">예약 가능한 시간대가 없는 날입니다.</p>
                </div>
            )}

            {!!user && isAvailable && (
                <div className="w-full max-h-[500px] overflow-y-auto flex flex-col gap-3 pr-2 custom-scrollbar">
                    {expandedTimeslots
                        .filter(timeslot => {
                            // Filter logic: Check if timeslot overlaps with any booking on this date
                            const dateBookings = bookings.filter((booking) => {
                                const [bYear, bMonth, bDay] = booking.when.split("-").map(Number);
                                return bYear === now.getFullYear() && 
                                       bMonth === (now.getMonth() + 1) && 
                                       bDay === now.getDate();
                            });

                            const isBooked = dateBookings.some(booking => {
                                // Google Calendar events might not have timeSlot, handle gracefully if needed?
                                // Assuming IBooking structure here as previously used
                                if (!booking.timeSlot) return false; 

                                const [startHour, startMinute] = timeslot.startTime.split(":");
                                const startTime = Number(startHour) * 60 + Number(startMinute);
                                const [endHour, endMinute] = timeslot.endTime.split(":");
                                const endTime = Number(endHour) * 60 + Number(endMinute);

                                const [bStartHour, bStartMinute] = booking.timeSlot.startTime.split(":");
                                const bookingStartTime = Number(bStartHour) * 60 + Number(bStartMinute);
                                const [bEndHour, bEndMinute] = booking.timeSlot.endTime.split(":");
                                const bookingEndTime = Number(bEndHour) * 60 + Number(bEndMinute);

                                return Math.max(startTime, bookingStartTime) < Math.min(endTime, bookingEndTime);
                            });

                            return !isBooked;
                        })
                        .sort((a, b) => a.startTime.localeCompare(b.startTime))
                        .map((timeslot) => (
                        <button
                            type="button"
                            role="button"
                            key={`${timeslot.startTime}-${timeslot.endTime}`}
                            className={clsx(
                                "w-full py-2 px-6 rounded-xl border-2 border-[#1A8DF7] bg-white text-[#1A8DF7] font-bold text-lg transition-all duration-200",
                                "hover:bg-blue-50 active:scale-[0.98] focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
                            )}
                            onClick={() => onSelectTimeslot(timeslot)}
                        >
                            <span>{timeslot.startTime.substring(0, 5)}</span>
                        </button>
                    ))}
                </div>
            )}
        </div>
    </Suspense>
}
