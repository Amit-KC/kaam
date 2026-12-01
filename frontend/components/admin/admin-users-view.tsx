"use client";

import { Search, UsersRound } from "lucide-react";

import { ApiErrorBanner } from "@/components/feedback/api-error-banner";
import { EmptyState } from "@/components/feedback/empty-state";
import { PaginationBar } from "@/components/feedback/pagination-bar";
import { TableRowsSkeleton } from "@/components/feedback/skeletons";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatDate } from "@/lib/format";
import { useUsers } from "@/lib/queries";
import { useSyncedInput, useUrlState } from "@/lib/use-url-state";

const PAGE_SIZE = 20;

export function AdminUsersView() {
  const url = useUrlState();
  const q = url.get("q") ?? "";
  const role = url.get("role") ?? "all";
  const page = url.getNumber("page", 1);

  const [search, setSearch] = useSyncedInput(q, (value) => url.set({ q: value }));

  const users = useUsers({
    q: q || undefined,
    role: role === "all" ? undefined : role,
    sort: "-created_at",
    page,
    page_size: PAGE_SIZE,
  });

  return (
    <div className="space-y-6">
      <h1 className="text-h1">Users</h1>
      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
            aria-hidden
          />
          <Input
            type="search"
            aria-label="Search users"
            placeholder="Search by name or email"
            className="pl-9"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <Select value={role} onValueChange={(v) => url.set({ role: v === "all" ? null : v })}>
          <SelectTrigger aria-label="Role" className="w-full sm:w-44">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Any role</SelectItem>
            <SelectItem value="CUSTOMER">Customers</SelectItem>
            <SelectItem value="ADMIN">Admins</SelectItem>
          </SelectContent>
        </Select>
      </div>

      {users.isError ? (
        <ApiErrorBanner
          message="Couldn't load users. Check your connection and try again."
          onRetry={() => void users.refetch()}
        />
      ) : (
        <div className="space-y-4">
          <div className="overflow-hidden rounded-md border bg-card">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Name</TableHead>
                  <TableHead>Email</TableHead>
                  <TableHead>Phone</TableHead>
                  <TableHead>Role</TableHead>
                  <TableHead>Joined</TableHead>
                  <TableHead className="text-right">Bookings</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {!users.data ? (
                  <TableRowsSkeleton cols={6} />
                ) : (
                  users.data.items.map((u) => (
                    <TableRow key={u.id}>
                      <TableCell className="font-medium">
                        {u.full_name}
                        {!u.is_active && (
                          <span className="ml-2 text-sm font-normal text-muted-foreground">
                            (disabled)
                          </span>
                        )}
                      </TableCell>
                      <TableCell>{u.email}</TableCell>
                      <TableCell>
                        {u.phone ?? <span className="text-muted-foreground">None</span>}
                      </TableCell>
                      <TableCell>
                        <span className="inline-flex h-6 items-center rounded-full border bg-sunken px-2.5 text-[13px] font-medium">
                          {u.role === "ADMIN" ? "Admin" : "Customer"}
                        </span>
                      </TableCell>
                      <TableCell className="text-muted-foreground">
                        {formatDate(u.created_at)}
                      </TableCell>
                      <TableCell className="text-right">{u.booking_count}</TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
            {users.data?.items.length === 0 && (
              <EmptyState
                icon={UsersRound}
                title="No users match"
                body="Try another name or email."
              />
            )}
          </div>
          {users.data && (
            <PaginationBar
              page={page}
              pageSize={PAGE_SIZE}
              total={users.data.total}
              onPageChange={(p) => url.set({ page: p > 1 ? p : null })}
            />
          )}
        </div>
      )}
    </div>
  );
}
