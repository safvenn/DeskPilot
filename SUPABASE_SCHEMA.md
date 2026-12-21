# DeskPilot Supabase schema and data

**Private · Employee and internal support records**  
Keep this file out of public repositories and shared logs.

Captured on 2026-12-21 17:09:31 UTC through Supabase MCP. The public schema has 10 tables, 88 columns and 33 records. Row-level security is enabled on all 10 tables. This snapshot includes records that individual signed-in users may not see.

| Public table | Columns | Rows |
| --- | --- | --- |
| [departments](#departments) | 4 | 4 |
| [roles](#roles) | 4 | 4 |
| [employees](#employees) | 13 | 4 |
| [leave_types](#leave_types) | 6 | 3 |
| [leave_balances](#leave_balances) | 9 | 12 |
| [leave_requests](#leave_requests) | 12 | 1 |
| [it_assets](#it_assets) | 12 | 3 |
| [tickets](#tickets) | 13 | 2 |
| [ticket_comments](#ticket_comments) | 6 | 0 |
| [audit_logs](#audit_logs) | 9 | 0 |

The summaries use names for linked records where available. Expand **Stored values** to see every column, including UUIDs, timestamps and nulls. Auth and storage tables are outside this snapshot.

## departments

| Column | PostgreSQL type | Nullable | Default or generation |
| --- | --- | --- | --- |
| `id` | uuid | No | `gen_random_uuid()` |
| `name` | text | No | — |
| `description` | text | Yes | — |
| `created_at` | timestamp with time zone | No | `now()` |

### Constraints

- `PRIMARY KEY (id)`
- `UNIQUE (name)`

### Records (4)

| name | description |
| --- | --- |
| Engineering | Software Development |
| Finance | Financial Operations |
| HR | Human Resources |
| IT | Information Technology |

<details>
<summary>Stored values · departments</summary>

```json
[
  {
    "id": "09f794e7-256a-402f-b954-037ef80c9510",
    "name": "Engineering",
    "description": "Software Development",
    "created_at": "2026-12-21T08:42:06.323706+00:00"
  },
  {
    "id": "235baee5-8d3e-4323-bf9f-f9870941c2b8",
    "name": "Finance",
    "description": "Financial Operations",
    "created_at": "2026-12-21T08:42:06.323706+00:00"
  },
  {
    "id": "757110d4-2017-4c6b-b051-01ead386a9b1",
    "name": "HR",
    "description": "Human Resources",
    "created_at": "2026-12-21T08:42:06.323706+00:00"
  },
  {
    "id": "b3b46fb2-3a9b-4fd3-af88-4f98a0d40cb5",
    "name": "IT",
    "description": "Information Technology",
    "created_at": "2026-12-21T08:42:06.323706+00:00"
  }
]
```

</details>

## roles

| Column | PostgreSQL type | Nullable | Default or generation |
| --- | --- | --- | --- |
| `id` | uuid | No | `gen_random_uuid()` |
| `name` | text | No | — |
| `description` | text | Yes | — |
| `created_at` | timestamp with time zone | No | `now()` |

### Constraints

- `PRIMARY KEY (id)`
- `UNIQUE (name)`

### Records (4)

| name | description |
| --- | --- |
| employee | Regular employee |
| it_admin | IT administrator |
| hr_admin | HR administrator |
| manager | Department manager |

<details>
<summary>Stored values · roles</summary>

```json
[
  {
    "id": "2073562d-cbbc-44ad-99a2-929f0c537b8e",
    "name": "employee",
    "description": "Regular employee",
    "created_at": "2026-12-21T08:42:06.323706+00:00"
  },
  {
    "id": "3bbb5b66-cc8f-40a9-9526-84f0cfafc816",
    "name": "it_admin",
    "description": "IT administrator",
    "created_at": "2026-12-21T08:42:06.323706+00:00"
  },
  {
    "id": "808882c0-b830-4c2c-8b4d-f74dd44b6ff6",
    "name": "hr_admin",
    "description": "HR administrator",
    "created_at": "2026-12-21T08:42:06.323706+00:00"
  },
  {
    "id": "cedce156-0127-4037-bd9e-f308174bb73a",
    "name": "manager",
    "description": "Department manager",
    "created_at": "2026-12-21T08:42:06.323706+00:00"
  }
]
```

</details>

## employees

| Column | PostgreSQL type | Nullable | Default or generation |
| --- | --- | --- | --- |
| `id` | uuid | No | `gen_random_uuid()` |
| `auth_user_id` | uuid | Yes | — |
| `employee_code` | character varying(20) | No | — |
| `full_name` | text | No | — |
| `email` | text | No | — |
| `department_id` | uuid | No | — |
| `role_id` | uuid | No | — |
| `designation` | text | No | — |
| `joining_date` | date | No | — |
| `manager_id` | uuid | Yes | — |
| `is_active` | boolean | No | `true` |
| `created_at` | timestamp with time zone | No | `now()` |
| `updated_at` | timestamp with time zone | No | `now()` |

### Constraints

- `FOREIGN KEY (auth_user_id) REFERENCES auth.users(id) ON DELETE SET NULL`
- `FOREIGN KEY (department_id) REFERENCES departments(id)`
- `FOREIGN KEY (manager_id) REFERENCES employees(id)`
- `FOREIGN KEY (role_id) REFERENCES roles(id)`
- `PRIMARY KEY (id)`
- `UNIQUE (auth_user_id)`
- `UNIQUE (email)`
- `UNIQUE (employee_code)`

### Records (4)

| employee code | full name | department | role | is active |
| --- | --- | --- | --- | --- |
| EMP003 | Priya Menon | HR | hr_admin | true |
| EMP004 | Amal Joseph | IT | it_admin | true |
| EMP002 | Rahul Nair | IT | manager | true |
| EMP001 | Arjun Kumar | IT | employee | true |

<details>
<summary>Stored values · employees</summary>

```json
[
  {
    "id": "29f176f1-bc60-4295-8dea-e717313a36a2",
    "auth_user_id": "8b5b8a1d-3da4-4a7e-b1c1-4956b0d0445f",
    "employee_code": "EMP003",
    "full_name": "Priya Menon",
    "email": "priya@example.com",
    "department_id": "757110d4-2017-4c6b-b051-01ead386a9b1",
    "role_id": "808882c0-b830-4c2c-8b4d-f74dd44b6ff6",
    "designation": "HR Administrator",
    "joining_date": "2024-06-12",
    "manager_id": null,
    "is_active": true,
    "created_at": "2026-12-21T08:44:59.79493+00:00",
    "updated_at": "2026-12-21T08:44:59.79493+00:00"
  },
  {
    "id": "95bee15c-e42b-4586-b65e-68cb0600643b",
    "auth_user_id": "267ec2f9-a9b2-43ed-9971-e96ae90e639a",
    "employee_code": "EMP004",
    "full_name": "Amal Joseph",
    "email": "amal@example.com",
    "department_id": "b3b46fb2-3a9b-4fd3-af88-4f98a0d40cb5",
    "role_id": "3bbb5b66-cc8f-40a9-9526-84f0cfafc816",
    "designation": "IT Administrator",
    "joining_date": "2025-08-20",
    "manager_id": "9e669251-4aa6-4abf-95f8-eadf1b3ae9da",
    "is_active": true,
    "created_at": "2026-12-21T08:44:59.79493+00:00",
    "updated_at": "2026-12-21T08:44:59.79493+00:00"
  },
  {
    "id": "9e669251-4aa6-4abf-95f8-eadf1b3ae9da",
    "auth_user_id": "8caa16b4-5d5a-444b-8536-0bed6b8c3145",
    "employee_code": "EMP002",
    "full_name": "Rahul Nair",
    "email": "rahul@example.com",
    "department_id": "b3b46fb2-3a9b-4fd3-af88-4f98a0d40cb5",
    "role_id": "cedce156-0127-4037-bd9e-f308174bb73a",
    "designation": "IT Manager",
    "joining_date": "2023-03-15",
    "manager_id": null,
    "is_active": true,
    "created_at": "2026-12-21T08:44:59.79493+00:00",
    "updated_at": "2026-12-21T08:44:59.79493+00:00"
  },
  {
    "id": "aeef6cc0-1ec4-40e2-8c21-85d7a9cd9b76",
    "auth_user_id": "6e6c4d07-3812-4fa2-b8a4-8e9bcd7759ab",
    "employee_code": "EMP001",
    "full_name": "Arjun Kumar",
    "email": "arjun@example.com",
    "department_id": "b3b46fb2-3a9b-4fd3-af88-4f98a0d40cb5",
    "role_id": "2073562d-cbbc-44ad-99a2-929f0c537b8e",
    "designation": "Software Developer",
    "joining_date": "2026-01-10",
    "manager_id": "9e669251-4aa6-4abf-95f8-eadf1b3ae9da",
    "is_active": true,
    "created_at": "2026-12-21T08:43:04.754941+00:00",
    "updated_at": "2026-12-21T08:43:04.754941+00:00"
  }
]
```

</details>

## leave_types

| Column | PostgreSQL type | Nullable | Default or generation |
| --- | --- | --- | --- |
| `id` | uuid | No | `gen_random_uuid()` |
| `name` | text | No | — |
| `description` | text | Yes | — |
| `default_annual_days` | numeric(5,2) | No | — |
| `is_active` | boolean | No | `true` |
| `created_at` | timestamp with time zone | No | `now()` |

### Constraints

- `CHECK ((default_annual_days >= (0)::numeric))`
- `PRIMARY KEY (id)`
- `UNIQUE (name)`

### Records (3)

| name | default annual days | is active |
| --- | --- | --- |
| Annual Leave | 20 | true |
| Sick Leave | 10 | true |
| Casual Leave | 12 | true |

<details>
<summary>Stored values · leave_types</summary>

```json
[
  {
    "id": "71d1069d-c7cc-44a0-acca-f82dacb16bc5",
    "name": "Annual Leave",
    "description": null,
    "default_annual_days": 20,
    "is_active": true,
    "created_at": "2026-12-21T08:42:06.323706+00:00"
  },
  {
    "id": "ca278d9a-e435-4dc0-863b-094a3f8e6c0c",
    "name": "Sick Leave",
    "description": null,
    "default_annual_days": 10,
    "is_active": true,
    "created_at": "2026-12-21T08:42:06.323706+00:00"
  },
  {
    "id": "d063fd54-779b-4f9f-a3f5-07bd4a143773",
    "name": "Casual Leave",
    "description": null,
    "default_annual_days": 12,
    "is_active": true,
    "created_at": "2026-12-21T08:42:06.323706+00:00"
  }
]
```

</details>

## leave_balances

| Column | PostgreSQL type | Nullable | Default or generation |
| --- | --- | --- | --- |
| `id` | uuid | No | `gen_random_uuid()` |
| `employee_id` | uuid | No | — |
| `leave_type_id` | uuid | No | — |
| `year` | integer | No | — |
| `allocated_days` | numeric(5,2) | No | — |
| `used_days` | numeric(5,2) | No | `0` |
| `carried_forward_days` | numeric(5,2) | No | `0` |
| `remaining_days` | numeric(5,2) | Yes | Generated · `((allocated_days + carried_forward_days) - used_days)` |
| `updated_at` | timestamp with time zone | No | `now()` |

### Constraints

- `CHECK ((allocated_days >= (0)::numeric))`
- `CHECK ((carried_forward_days >= (0)::numeric))`
- `CHECK ((used_days <= (allocated_days + carried_forward_days)))`
- `CHECK ((used_days >= (0)::numeric))`
- `CHECK ((year >= 2000))`
- `FOREIGN KEY (employee_id) REFERENCES employees(id)`
- `FOREIGN KEY (leave_type_id) REFERENCES leave_types(id)`
- `PRIMARY KEY (id)`
- `UNIQUE (employee_id, leave_type_id, year)`
- `UNIQUE (employee_id, leave_type_id, year)`

### Records (12)

| employee | leave type | year | allocated days | used days | carried forward days | remaining days |
| --- | --- | --- | --- | --- | --- | --- |
| Rahul Nair | Annual Leave | 2026 | 20 | 0 | 0 | 20 |
| Arjun Kumar | Annual Leave | 2026 | 20 | 0 | 0 | 20 |
| Rahul Nair | Sick Leave | 2026 | 10 | 0 | 0 | 10 |
| Arjun Kumar | Casual Leave | 2026 | 12 | 0 | 0 | 12 |
| Amal Joseph | Sick Leave | 2026 | 10 | 0 | 0 | 10 |
| Amal Joseph | Casual Leave | 2026 | 12 | 0 | 0 | 12 |
| Priya Menon | Annual Leave | 2026 | 20 | 0 | 0 | 20 |
| Priya Menon | Sick Leave | 2026 | 10 | 0 | 0 | 10 |
| Arjun Kumar | Sick Leave | 2026 | 10 | 0 | 0 | 10 |
| Rahul Nair | Casual Leave | 2026 | 12 | 0 | 0 | 12 |
| Priya Menon | Casual Leave | 2026 | 12 | 0 | 0 | 12 |
| Amal Joseph | Annual Leave | 2026 | 20 | 0 | 0 | 20 |

<details>
<summary>Stored values · leave_balances</summary>

```json
[
  {
    "id": "31cf2ef3-59b5-4b4e-888a-40ae376d7edc",
    "employee_id": "9e669251-4aa6-4abf-95f8-eadf1b3ae9da",
    "leave_type_id": "71d1069d-c7cc-44a0-acca-f82dacb16bc5",
    "year": 2026,
    "allocated_days": 20,
    "used_days": 0,
    "carried_forward_days": 0,
    "remaining_days": 20,
    "updated_at": "2026-12-21T08:49:55.919569+00:00"
  },
  {
    "id": "42bdb090-a480-4eb7-8a76-57124cdd248c",
    "employee_id": "aeef6cc0-1ec4-40e2-8c21-85d7a9cd9b76",
    "leave_type_id": "71d1069d-c7cc-44a0-acca-f82dacb16bc5",
    "year": 2026,
    "allocated_days": 20,
    "used_days": 0,
    "carried_forward_days": 0,
    "remaining_days": 20,
    "updated_at": "2026-12-21T08:49:55.919569+00:00"
  },
  {
    "id": "4559a208-a736-4a85-bc2f-72e4f7c404ab",
    "employee_id": "9e669251-4aa6-4abf-95f8-eadf1b3ae9da",
    "leave_type_id": "ca278d9a-e435-4dc0-863b-094a3f8e6c0c",
    "year": 2026,
    "allocated_days": 10,
    "used_days": 0,
    "carried_forward_days": 0,
    "remaining_days": 10,
    "updated_at": "2026-12-21T08:49:55.919569+00:00"
  },
  {
    "id": "4b631ade-be41-4142-a5fb-945d04dcec67",
    "employee_id": "aeef6cc0-1ec4-40e2-8c21-85d7a9cd9b76",
    "leave_type_id": "d063fd54-779b-4f9f-a3f5-07bd4a143773",
    "year": 2026,
    "allocated_days": 12,
    "used_days": 0,
    "carried_forward_days": 0,
    "remaining_days": 12,
    "updated_at": "2026-12-21T08:49:55.919569+00:00"
  },
  {
    "id": "5490afbc-2764-4c4a-9dd3-02c5a6181786",
    "employee_id": "95bee15c-e42b-4586-b65e-68cb0600643b",
    "leave_type_id": "ca278d9a-e435-4dc0-863b-094a3f8e6c0c",
    "year": 2026,
    "allocated_days": 10,
    "used_days": 0,
    "carried_forward_days": 0,
    "remaining_days": 10,
    "updated_at": "2026-12-21T08:49:55.919569+00:00"
  },
  {
    "id": "5d4708d8-d339-406e-a162-9ac01715877a",
    "employee_id": "95bee15c-e42b-4586-b65e-68cb0600643b",
    "leave_type_id": "d063fd54-779b-4f9f-a3f5-07bd4a143773",
    "year": 2026,
    "allocated_days": 12,
    "used_days": 0,
    "carried_forward_days": 0,
    "remaining_days": 12,
    "updated_at": "2026-12-21T08:49:55.919569+00:00"
  },
  {
    "id": "a911781a-b308-42b8-a323-de8539045221",
    "employee_id": "29f176f1-bc60-4295-8dea-e717313a36a2",
    "leave_type_id": "71d1069d-c7cc-44a0-acca-f82dacb16bc5",
    "year": 2026,
    "allocated_days": 20,
    "used_days": 0,
    "carried_forward_days": 0,
    "remaining_days": 20,
    "updated_at": "2026-12-21T08:49:55.919569+00:00"
  },
  {
    "id": "b98b568c-c74c-452f-bb38-e404b12ffb21",
    "employee_id": "29f176f1-bc60-4295-8dea-e717313a36a2",
    "leave_type_id": "ca278d9a-e435-4dc0-863b-094a3f8e6c0c",
    "year": 2026,
    "allocated_days": 10,
    "used_days": 0,
    "carried_forward_days": 0,
    "remaining_days": 10,
    "updated_at": "2026-12-21T08:49:55.919569+00:00"
  },
  {
    "id": "baa47bc2-a990-4322-9cdd-4d46e5ef2d06",
    "employee_id": "aeef6cc0-1ec4-40e2-8c21-85d7a9cd9b76",
    "leave_type_id": "ca278d9a-e435-4dc0-863b-094a3f8e6c0c",
    "year": 2026,
    "allocated_days": 10,
    "used_days": 0,
    "carried_forward_days": 0,
    "remaining_days": 10,
    "updated_at": "2026-12-21T08:49:55.919569+00:00"
  },
  {
    "id": "d17e48e4-02c9-4e79-b604-08848868da41",
    "employee_id": "9e669251-4aa6-4abf-95f8-eadf1b3ae9da",
    "leave_type_id": "d063fd54-779b-4f9f-a3f5-07bd4a143773",
    "year": 2026,
    "allocated_days": 12,
    "used_days": 0,
    "carried_forward_days": 0,
    "remaining_days": 12,
    "updated_at": "2026-12-21T08:49:55.919569+00:00"
  },
  {
    "id": "d6a87d2b-06c1-4f87-866b-9b85ccbe159d",
    "employee_id": "29f176f1-bc60-4295-8dea-e717313a36a2",
    "leave_type_id": "d063fd54-779b-4f9f-a3f5-07bd4a143773",
    "year": 2026,
    "allocated_days": 12,
    "used_days": 0,
    "carried_forward_days": 0,
    "remaining_days": 12,
    "updated_at": "2026-12-21T08:49:55.919569+00:00"
  },
  {
    "id": "d8387108-923d-46ee-8b18-48c604e7d095",
    "employee_id": "95bee15c-e42b-4586-b65e-68cb0600643b",
    "leave_type_id": "71d1069d-c7cc-44a0-acca-f82dacb16bc5",
    "year": 2026,
    "allocated_days": 20,
    "used_days": 0,
    "carried_forward_days": 0,
    "remaining_days": 20,
    "updated_at": "2026-12-21T08:49:55.919569+00:00"
  }
]
```

</details>

## leave_requests

| Column | PostgreSQL type | Nullable | Default or generation |
| --- | --- | --- | --- |
| `id` | uuid | No | `gen_random_uuid()` |
| `employee_id` | uuid | No | — |
| `leave_type_id` | uuid | No | — |
| `start_date` | date | No | — |
| `end_date` | date | No | — |
| `total_days` | numeric(5,2) | No | — |
| `reason` | text | Yes | — |
| `status` | text | No | `'pending'::text` |
| `reviewed_by` | uuid | Yes | — |
| `reviewed_at` | timestamp with time zone | Yes | — |
| `created_at` | timestamp with time zone | No | `now()` |
| `updated_at` | timestamp with time zone | No | `now()` |

### Constraints

- `CHECK ((end_date >= start_date))`
- `CHECK ((status = ANY (ARRAY['pending'::text, 'approved'::text, 'rejected'::text, 'cancelled'::text])))`
- `CHECK ((total_days > (0)::numeric))`
- `CHECK ((end_date >= start_date))`
- `FOREIGN KEY (employee_id) REFERENCES employees(id)`
- `FOREIGN KEY (leave_type_id) REFERENCES leave_types(id)`
- `FOREIGN KEY (reviewed_by) REFERENCES employees(id)`
- `PRIMARY KEY (id)`

### Records (1)

| employee | leave type | start date | end date | total days | status |
| --- | --- | --- | --- | --- | --- |
| Arjun Kumar | Sick Leave | 2026-12-22 | 2026-12-23 | 2 | pending |

<details>
<summary>Stored values · leave_requests</summary>

```json
[
  {
    "id": "f2b7d678-0d00-4a9b-bef9-92a306ec0c0d",
    "employee_id": "aeef6cc0-1ec4-40e2-8c21-85d7a9cd9b76",
    "leave_type_id": "ca278d9a-e435-4dc0-863b-094a3f8e6c0c",
    "start_date": "2026-12-22",
    "end_date": "2026-12-23",
    "total_days": 2,
    "reason": "Fever and headache",
    "status": "pending",
    "reviewed_by": null,
    "reviewed_at": null,
    "created_at": "2026-12-21T08:51:31.015011+00:00",
    "updated_at": "2026-12-21T08:51:31.015011+00:00"
  }
]
```

</details>

## it_assets

| Column | PostgreSQL type | Nullable | Default or generation |
| --- | --- | --- | --- |
| `id` | uuid | No | `gen_random_uuid()` |
| `asset_code` | text | No | — |
| `asset_name` | text | No | — |
| `asset_type` | text | No | — |
| `serial_number` | text | Yes | — |
| `assigned_to` | uuid | Yes | — |
| `assigned_at` | timestamp with time zone | Yes | — |
| `purchase_date` | date | Yes | — |
| `warranty_expiry` | date | Yes | — |
| `status` | text | No | `'available'::text` |
| `created_at` | timestamp with time zone | No | `now()` |
| `updated_at` | timestamp with time zone | No | `now()` |

### Constraints

- `CHECK ((status = ANY (ARRAY['available'::text, 'assigned'::text, 'maintenance'::text, 'retired'::text])))`
- `FOREIGN KEY (assigned_to) REFERENCES employees(id)`
- `PRIMARY KEY (id)`
- `UNIQUE (asset_code)`
- `UNIQUE (serial_number)`

### Records (3)

| asset code | asset name | assigned to | status |
| --- | --- | --- | --- |
| AST001 | Lenovo ThinkPad | Arjun Kumar | assigned |
| AST003 | HP ProBook | NULL | available |
| AST002 | Dell Monitor | Arjun Kumar | assigned |

<details>
<summary>Stored values · it_assets</summary>

```json
[
  {
    "id": "4980484d-44dc-4f37-a722-401d695cc96f",
    "asset_code": "AST001",
    "asset_name": "Lenovo ThinkPad",
    "asset_type": "Laptop",
    "serial_number": "SN10001",
    "assigned_to": "aeef6cc0-1ec4-40e2-8c21-85d7a9cd9b76",
    "assigned_at": "2026-12-21T08:53:32.181979+00:00",
    "purchase_date": null,
    "warranty_expiry": null,
    "status": "assigned",
    "created_at": "2026-12-21T08:53:32.181979+00:00",
    "updated_at": "2026-12-21T08:53:32.181979+00:00"
  },
  {
    "id": "68efbe68-dc0a-4c2a-bc26-589313ebeb4a",
    "asset_code": "AST003",
    "asset_name": "HP ProBook",
    "asset_type": "Laptop",
    "serial_number": "SN10003",
    "assigned_to": null,
    "assigned_at": null,
    "purchase_date": null,
    "warranty_expiry": null,
    "status": "available",
    "created_at": "2026-12-21T08:53:32.181979+00:00",
    "updated_at": "2026-12-21T08:53:32.181979+00:00"
  },
  {
    "id": "83c2a51e-aad1-40bb-b49d-cd1a0713d42f",
    "asset_code": "AST002",
    "asset_name": "Dell Monitor",
    "asset_type": "Monitor",
    "serial_number": "SN10002",
    "assigned_to": "aeef6cc0-1ec4-40e2-8c21-85d7a9cd9b76",
    "assigned_at": "2026-12-21T08:53:32.181979+00:00",
    "purchase_date": null,
    "warranty_expiry": null,
    "status": "assigned",
    "created_at": "2026-12-21T08:53:32.181979+00:00",
    "updated_at": "2026-12-21T08:53:32.181979+00:00"
  }
]
```

</details>

## tickets

| Column | PostgreSQL type | Nullable | Default or generation |
| --- | --- | --- | --- |
| `id` | uuid | No | `gen_random_uuid()` |
| `ticket_number` | bigint | No | Identity (always) |
| `employee_id` | uuid | No | — |
| `assigned_to` | uuid | Yes | — |
| `title` | text | No | — |
| `description` | text | No | — |
| `category` | text | No | — |
| `priority` | text | No | `'medium'::text` |
| `status` | text | No | `'open'::text` |
| `source` | text | No | `'agent'::text` |
| `resolved_at` | timestamp with time zone | Yes | — |
| `created_at` | timestamp with time zone | No | `now()` |
| `updated_at` | timestamp with time zone | No | `now()` |

### Constraints

- `CHECK ((category = ANY (ARRAY['HR'::text, 'IT'::text])))`
- `CHECK ((priority = ANY (ARRAY['low'::text, 'medium'::text, 'high'::text, 'critical'::text])))`
- `CHECK ((source = ANY (ARRAY['agent'::text, 'web'::text, 'voice'::text])))`
- `CHECK ((status = ANY (ARRAY['open'::text, 'in_progress'::text, 'resolved'::text, 'closed'::text])))`
- `FOREIGN KEY (assigned_to) REFERENCES employees(id)`
- `FOREIGN KEY (employee_id) REFERENCES employees(id)`
- `PRIMARY KEY (id)`
- `UNIQUE (ticket_number)`

### Records (2)

| ticket number | title | category | priority | status |
| --- | --- | --- | --- | --- |
| 1 | Laptop not working | IT | high | open |
| 2 | Salary slip required | HR | medium | open |

<details>
<summary>Stored values · tickets</summary>

```json
[
  {
    "id": "6b163261-ce30-4ca8-8aa4-08339381ae96",
    "ticket_number": 1,
    "employee_id": "aeef6cc0-1ec4-40e2-8c21-85d7a9cd9b76",
    "assigned_to": "95bee15c-e42b-4586-b65e-68cb0600643b",
    "title": "Laptop not working",
    "description": "Laptop is not starting after an update.",
    "category": "IT",
    "priority": "high",
    "status": "open",
    "source": "web",
    "resolved_at": null,
    "created_at": "2026-12-21T08:53:32.181979+00:00",
    "updated_at": "2026-12-21T08:53:32.181979+00:00"
  },
  {
    "id": "ad68314e-6cf7-463e-ac61-d99b5ad111b2",
    "ticket_number": 2,
    "employee_id": "aeef6cc0-1ec4-40e2-8c21-85d7a9cd9b76",
    "assigned_to": "29f176f1-bc60-4295-8dea-e717313a36a2",
    "title": "Salary slip required",
    "description": "Need last month salary slip.",
    "category": "HR",
    "priority": "medium",
    "status": "open",
    "source": "web",
    "resolved_at": null,
    "created_at": "2026-12-21T08:53:32.181979+00:00",
    "updated_at": "2026-12-21T08:53:32.181979+00:00"
  }
]
```

</details>

## ticket_comments

| Column | PostgreSQL type | Nullable | Default or generation |
| --- | --- | --- | --- |
| `id` | uuid | No | `gen_random_uuid()` |
| `ticket_id` | uuid | No | — |
| `author_id` | uuid | No | — |
| `message` | text | No | — |
| `is_internal` | boolean | No | `false` |
| `created_at` | timestamp with time zone | No | `now()` |

### Constraints

- `FOREIGN KEY (author_id) REFERENCES employees(id)`
- `FOREIGN KEY (ticket_id) REFERENCES tickets(id) ON DELETE CASCADE`
- `PRIMARY KEY (id)`

No rows at capture time.

## audit_logs

| Column | PostgreSQL type | Nullable | Default or generation |
| --- | --- | --- | --- |
| `id` | uuid | No | `gen_random_uuid()` |
| `employee_id` | uuid | Yes | — |
| `request_id` | uuid | No | — |
| `action` | text | No | — |
| `tool_name` | text | Yes | — |
| `status` | text | No | — |
| `metadata` | jsonb | No | `'{}'::jsonb` |
| `execution_time_ms` | integer | Yes | — |
| `created_at` | timestamp with time zone | No | `now()` |

### Constraints

- `CHECK ((execution_time_ms >= 0))`
- `CHECK ((status = ANY (ARRAY['success'::text, 'failed'::text, 'blocked'::text])))`
- `FOREIGN KEY (employee_id) REFERENCES employees(id)`
- `PRIMARY KEY (id)`

No rows at capture time.
