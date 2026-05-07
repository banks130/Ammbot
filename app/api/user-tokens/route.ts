import { NextRequest, NextResponse } from 'next/server';

export async function GET(request: NextRequest) {
  try {
    const { searchParams } = new URL(request.url);
    const wallet = searchParams.get('wallet');

    if (!wallet) {
      return NextResponse.json(
        { message: 'Wallet address required' },
        { status: 400 }
      );
    }

    // In production, fetch from Supabase
    // const { data, error } = await supabase
    //   .from('tokens')
    //   .select('*')
    //   .eq('user_id', userId);

    // For now, return empty list
    return NextResponse.json({
      tokens: [],
    });
  } catch (error) {
    console.error('API Error:', error);
    return NextResponse.json(
      {
        message: error instanceof Error ? error.message : 'Failed to fetch tokens',
      },
      { status: 500 }
    );
  }
}
