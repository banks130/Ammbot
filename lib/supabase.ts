import { createClient } from '@supabase/supabase-js';

const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL || '';
const supabaseAnonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY || '';
const supabaseServiceRoleKey = process.env.SUPABASE_SERVICE_ROLE_KEY || '';

// Client-side Supabase client
export const supabase = createClient(supabaseUrl, supabaseAnonKey);

// Server-side Supabase client with service role
export const supabaseServer = createClient(supabaseUrl, supabaseServiceRoleKey);

export type Database = {
  public: {
    Tables: {
      profiles: {
        Row: {
          id: string;
          wallet_address: string;
          created_at: string;
          updated_at: string;
        };
        Insert: {
          id: string;
          wallet_address: string;
        };
        Update: {
          wallet_address?: string;
          updated_at?: string;
        };
      };
      tokens: {
        Row: {
          id: string;
          user_id: string;
          mint_address: string;
          name: string;
          symbol: string;
          decimals: number;
          initial_supply: string;
          description?: string;
          logo_url?: string;
          created_at: string;
          updated_at: string;
        };
        Insert: {
          user_id: string;
          mint_address: string;
          name: string;
          symbol: string;
          decimals: number;
          initial_supply: string;
          description?: string;
          logo_url?: string;
        };
        Update: {
          description?: string;
          logo_url?: string;
          updated_at?: string;
        };
      };
      deployments: {
        Row: {
          id: string;
          token_id: string;
          transaction_signature: string;
          status: string;
          error_message?: string;
          network: string;
          created_at: string;
          updated_at: string;
        };
        Insert: {
          token_id: string;
          transaction_signature: string;
          status?: string;
          error_message?: string;
          network?: string;
        };
        Update: {
          status?: string;
          error_message?: string;
          updated_at?: string;
        };
      };
    };
  };
};
