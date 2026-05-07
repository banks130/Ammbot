-- Liquidity Pools Table
create table if not exists liquidity_pools (
  id uuid primary key default gen_random_uuid(),
  token_id uuid references tokens(id) on delete cascade not null,
  user_id uuid references profiles(id) on delete cascade not null,
  pool_address text unique,
  dex_program text not null, -- 'raydium' or 'orca'
  quote_token text not null, -- 'SOL' or other token
  initial_liquidity_value numeric not null,
  transaction_signature text,
  status text not null default 'pending', -- 'pending', 'active', 'failed'
  created_at timestamp with time zone default timezone('utc'::text, now()) not null,
  updated_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- Airdrops Table
create table if not exists airdrops (
  id uuid primary key default gen_random_uuid(),
  token_id uuid references tokens(id) on delete cascade not null,
  user_id uuid references profiles(id) on delete cascade not null,
  name text not null,
  recipients_count integer not null,
  amount_per_recipient text not null,
  total_amount text not null,
  csv_data text not null, -- encrypted
  transaction_signature text,
  status text not null default 'pending', -- 'pending', 'processing', 'completed', 'failed'
  created_at timestamp with time zone default timezone('utc'::text, now()) not null,
  updated_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- NFT Collections Table
create table if not exists nft_collections (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references profiles(id) on delete cascade not null,
  name text not null,
  symbol text not null,
  description text,
  image_url text,
  collection_address text unique,
  total_supply integer not null,
  transaction_signature text,
  status text not null default 'pending', -- 'pending', 'active', 'failed'
  created_at timestamp with time zone default timezone('utc'::text, now()) not null,
  updated_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- NFT Metadata Table
create table if not exists nft_metadata (
  id uuid primary key default gen_random_uuid(),
  collection_id uuid references nft_collections(id) on delete cascade not null,
  token_id uuid,
  name text not null,
  image_url text,
  attributes jsonb,
  metadata_uri text,
  created_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- Staking Programs Table
create table if not exists staking_programs (
  id uuid primary key default gen_random_uuid(),
  token_id uuid references tokens(id) on delete cascade not null,
  user_id uuid references profiles(id) on delete cascade not null,
  vault_address text unique,
  reward_rate numeric not null, -- APY percentage
  lock_period integer not null, -- in seconds
  total_staked text not null default '0',
  total_rewards text not null default '0',
  is_active boolean not null default false,
  created_at timestamp with time zone default timezone('utc'::text, now()) not null,
  updated_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- Token Analytics Table
create table if not exists token_analytics (
  id uuid primary key default gen_random_uuid(),
  token_id uuid references tokens(id) on delete cascade not null,
  holder_count integer default 0,
  transaction_count integer default 0,
  volume_24h text default '0',
  price numeric,
  market_cap text,
  updated_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- Token Management Actions Table (burn, freeze, revoke)
create table if not exists token_actions (
  id uuid primary key default gen_random_uuid(),
  token_id uuid references tokens(id) on delete cascade not null,
  user_id uuid references profiles(id) on delete cascade not null,
  action_type text not null, -- 'burn', 'freeze', 'revoke', 'mint'
  amount text,
  description text,
  transaction_signature text,
  status text not null default 'pending',
  created_at timestamp with time zone default timezone('utc'::text, now()) not null,
  updated_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- Enable RLS for new tables
alter table liquidity_pools enable row level security;
alter table airdrops enable row level security;
alter table nft_collections enable row level security;
alter table nft_metadata enable row level security;
alter table staking_programs enable row level security;
alter table token_analytics enable row level security;
alter table token_actions enable row level security;

-- Create policies for liquidity_pools
create policy "Users can only access their own liquidity pools"
  on liquidity_pools
  for all
  using (user_id = auth.uid());

-- Create policies for airdrops
create policy "Users can only access their own airdrops"
  on airdrops
  for all
  using (user_id = auth.uid());

-- Create policies for nft_collections
create policy "Users can only access their own NFT collections"
  on nft_collections
  for all
  using (user_id = auth.uid());

-- Create policies for nft_metadata
create policy "Users can access metadata for their collections"
  on nft_metadata
  for all
  using (collection_id in (select id from nft_collections where user_id = auth.uid()));

-- Create policies for staking_programs
create policy "Users can only access their own staking programs"
  on staking_programs
  for all
  using (user_id = auth.uid());

-- Create policies for token_analytics
create policy "Users can access analytics for their tokens"
  on token_analytics
  for all
  using (token_id in (select id from tokens where user_id = auth.uid()));

-- Create policies for token_actions
create policy "Users can only access their own token actions"
  on token_actions
  for all
  using (user_id = auth.uid());

-- Create indexes
create index liquidity_pools_token_id_idx on liquidity_pools(token_id);
create index liquidity_pools_user_id_idx on liquidity_pools(user_id);
create index airdrops_token_id_idx on airdrops(token_id);
create index airdrops_user_id_idx on airdrops(user_id);
create index nft_collections_user_id_idx on nft_collections(user_id);
create index nft_metadata_collection_id_idx on nft_metadata(collection_id);
create index staking_programs_token_id_idx on staking_programs(token_id);
create index token_analytics_token_id_idx on token_analytics(token_id);
create index token_actions_token_id_idx on token_actions(token_id);
