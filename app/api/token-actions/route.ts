import { NextRequest, NextResponse } from 'next/server';

export async function POST(request: NextRequest) {
  try {
    const { tokenMint, actionType, amount, description, publicKey } = await request.json();

    if (!tokenMint || !actionType || !publicKey) {
      return NextResponse.json({ message: 'Missing required fields' }, { status: 400 });
    }

    if (!['burn', 'freeze', 'revoke'].includes(actionType)) {
      return NextResponse.json({ message: 'Invalid action type' }, { status: 400 });
    }

    if (actionType === 'burn' && (!amount || isNaN(parseFloat(amount)) || parseFloat(amount) <= 0)) {
      return NextResponse.json({ message: 'Invalid burn amount' }, { status: 400 });
    }

    // In production: Execute token action on-chain
    const actionNames = { burn: 'Burned', freeze: 'Frozen', revoke: 'Revoked' };

    return NextResponse.json({
      success: true,
      data: {
        actionId: `action_${Date.now()}`,
        type: actionType,
        amount: amount || null,
        status: 'pending',
      },
      message: `Token ${actionNames[actionType as keyof typeof actionNames]} successfully`,
    });
  } catch (error) {
    console.error('Token action error:', error);
    return NextResponse.json(
      { message: error instanceof Error ? error.message : 'Failed to execute token action' },
      { status: 500 }
    );
  }
}
