// Shapes returned by the Kaam API (see /api/v1/openapi.json).

export type Role = "CUSTOMER" | "ADMIN";
export type BookingStatus = "PENDING" | "CONFIRMED" | "IN_PROGRESS" | "COMPLETED" | "CANCELLED";

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface User {
  id: number;
  email: string;
  full_name: string;
  phone: string | null;
  role: Role;
  is_active: boolean;
  created_at: string;
}

export interface AdminUser extends User {
  booking_count: number;
}

export interface AuthResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: User;
}

export interface CategoryBrief {
  id: number;
  name: string;
  slug: string;
  icon: string;
}

export interface Category extends CategoryBrief {
  service_count: number;
}

export interface Area {
  id: number;
  name: string;
  slug: string;
}

export interface ServiceListItem {
  id: number;
  name: string;
  slug: string;
  price: number;
  duration_minutes: number;
  is_active: boolean;
  category: CategoryBrief;
}

export interface ServiceDetail extends ServiceListItem {
  description: string;
  included: string[];
  next_available_at?: string | null;
}

export interface ServiceAdmin extends ServiceDetail {
  booking_count: number;
  created_at: string;
  updated_at: string;
}

export interface Slot {
  start: string;
  end: string;
  label: string;
  available: boolean;
  reason: "past" | "full" | null;
}

export interface DaySlots {
  date: string;
  service_id: number;
  duration_minutes: number;
  timezone: string;
  slots: Slot[];
}

export interface StatusHistoryEntry {
  from_status: BookingStatus | null;
  to_status: BookingStatus;
  note: string | null;
  created_at: string;
  changed_by: { id: number; full_name: string; role: Role } | null;
}

export interface Booking {
  id: number;
  reference: string;
  status: BookingStatus;
  scheduled_start: string;
  scheduled_end: string;
  price: number;
  address_line: string;
  notes: string | null;
  status_changed_at: string;
  created_at: string;
  updated_at: string;
  service: {
    id: number;
    name: string;
    slug: string;
    duration_minutes: number;
    category: CategoryBrief;
  };
  area: Area;
  technician: { id: number; full_name: string; phone: string | null };
}

export interface AdminBooking extends Booking {
  customer: { id: number; full_name: string; email: string; phone: string | null };
}

export interface BookingDetail extends AdminBooking {
  status_history: StatusHistoryEntry[];
  permissions: {
    allowed_transitions: BookingStatus[];
    can_cancel: boolean;
    cancel_blocked_reason: string | null;
  };
}

export interface BookingSummary {
  upcoming: number;
  past: number;
  cancelled: number;
  next_booking: Booking | null;
}

export type StatusCounts = Record<BookingStatus, number> & { total: number };
