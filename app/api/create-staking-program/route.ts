import { NextRequest, NextResponse } from 'next/server';

export async function POST(request: NextRequest) {
  try {
    const { tokenMint, rewardRate, lockPeriod, publicKey } = await request.json();

    if (!tokenMint || rewardRate === undefined || !lockPeriod || !publicKey) {
      return NextResponse.json({ message: 'Missing required fields' }, { status: 400 });
    }

    if (isNaN(parseFloat(rewardRate)) || parseFloat(rewardRate) < 0 || parseFloat(rewardRate) > 1000) {
      return NextResponse.json({ message: 'Invalid reward rate (0-1000%)' }, { status: 400 });
    }

    if (isNaN(parseInt(lockPeriod)) || parseInt(lockPeriod) <= 0) {
      return NextResponse.json({ message: 'Invalid lock period' }, { status: 400 });
    }

    // In production: Create PDA vault, mint reward tokens, setup instruction handlers
    const vaultAddress = `vault_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;

    return NextResponse.json({
      success: true,
      data: {
        vaultAddress,
        rewardRate,
        lockPeriod,
        status: 'active',
      },
      message: 'Staking program created successfully',
    });
  } catch (error) {
    console.error('Staking program creation error:', error);
    return NextResponse.json(
      { message: error instanceof Error ? error.message : 'Failed to create staking program' },
      { status: 500 }
    );
  }
}
