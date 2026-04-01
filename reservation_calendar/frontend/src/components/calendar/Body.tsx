import clsx from "clsx";
import { checkAvailableBookingDate } from "~/libs/utils";
import { IBooking, ICalendarEvent } from "~/types/booking";
import { ITimeSlot } from "~/types/timeslot";

interface BodyProps {
    year: number;
    month: number;
    days: number[];
    baseDate?: Date;
    timeslots: ITimeSlot[];
    bookings: Array<IBooking | ICalendarEvent>;
    onSelectDay: (date: Date) => void;
}

export default function Body({ year, month, days, baseDate, timeslots, bookings, onSelectDay }: BodyProps) {
    // 7일씩 나누어 2차원 배열로 변환
    const weeks = days.reduce<number[][]>((acc, day, i) => {
        const weekIndex = Math.floor(i / 7);

        if (!acc[weekIndex]) {
            acc[weekIndex] = [];
        }

        acc[weekIndex].push(day);
        return acc;
    }, []);

    const now = baseDate ?? new Date();

    return (
        <div className={clsx("min-w-[360px] h-full p-4")}>
            <table
                className={clsx("w-full h-full flex flex-col")}
            >
                <thead className="w-full mb-8">
                    <tr className="text-lg font-semibold border-b grid grid-cols-7 gap-4 pb-4">
                        <th className="text-center text-red-500">SUN</th>
                        <th className="text-center text-gray-700">MON</th>
                        <th className="text-center text-gray-700">TUE</th>
                        <th className="text-center text-gray-700">WED</th>
                        <th className="text-center text-gray-700">THU</th>
                        <th className="text-center text-gray-700">FRI</th>
                        <th className="text-center text-blue-500">SAT</th>
                    </tr>
                </thead>

                <tbody role="grid" role-label="calendar-body" className="w-full flex-1 flex flex-col justify-center gap-2">
                    {weeks.map((week, weekIndex) => (
                        <tr key={weekIndex} className="grid grid-cols-7 gap-4">
                            {week.map((day, dayIndex) => {
                                const weekday = dayIndex === 0 ? 6 : dayIndex - 1;
                                const isAvailable = checkAvailableBookingDate(now, timeslots, bookings, year, month, day, weekday);

                                return (
                                    <td
                                        role={day !== 0 ? "button" : undefined}
                                        role-label={day !== 0 ? `day-${day}` : undefined}
                                        key={dayIndex}
                                        className={clsx(
                                            "booking-cell flex justify-center items-center rounded-3xl w-14 h-14 select-none text-xl transition-all duration-200 mx-auto",
                                            { 'text-gray-300 bg-inherit hover:cursor-default': !isAvailable && day !== 0 },
                                            { 'invisible': day === 0 },
                                            { 'font-bold text-blue-600 bg-blue-50 hover:bg-blue-100 ring-2 ring-blue-100': isAvailable },
                                            { 'cursor-pointer transform hover:scale-110 active:scale-95 shadow-sm': isAvailable },
                                        )}
                                        onClick={() => isAvailable ? onSelectDay(new Date(year, month - 1, day)) : undefined}
                                    >
                                        {day !== 0 && day}
                                    </td>
                                );
                            })}
                        </tr>
                    ))}
                </tbody>
            </table>
        </div>
    );
}
