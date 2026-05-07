-- Create users table (extends Supabase auth)
create table if not exists profiles (
  id uuid references auth.users on delete cascade primary key,
  wallet_address text unique not null,
  created_at timestamp with time zone default timezone('utc'::text, now()) not null,
  updated_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- Create tokens table
create table if not exists tokens (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references profiles(id) on delete cascade not null,
  mint_address text unique not null,
  name text not null,
  symbol text not null,
  decimals integer not null,
  initial_supply text not null,
  description text,
  logo_url text,
  created_at timestamp with time zone default timezone('utc'::text, now()) not null,
  updated_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- Create token deployments table
create table if not exists deployments (
  id uuid primary key default gen_random_uuid(),
  token_id uuid references tokens(id) on delete cascade not null,
  transaction_signature text unique not null,
  status text not null default 'pending',
  error_message text,
  network text not null default 'devnet',
  created_at timestamp with time zone default timezone('utc'::text, now()) not null,
  updated_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- Enable RLS (Row Level Security)
alter table profiles enable row level security;
alter table tokens enable row level security;
alter table deployments enable row level security;

-- Create policies
create policy "Users can only access their own profile"
  on profiles
  for all
  using (auth.uid() = id);

create policy "Users can only access their own tokens"
  on tokens
  for all
  using (user_id = auth.uid());

create policy "Users can only access their own token deployments"
  on deployments
  for all
  using (token_id in (select id from tokens where user_id = auth.uid()));

-- Create indexes
create index tokens_user_id_idx on tokens(user_id);
create index deployments_token_id_idx on deployments(token_id);
create index deployments_status_idx on deployments(status);
