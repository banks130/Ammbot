import { NextRequest, NextResponse } from 'next/server';

export async function POST(request: NextRequest) {
  try {
    const { tokenMint, airdropName, amountPerRecipient, csvData, recipientCount, publicKey } = await request.json();

    if (!tokenMint || !airdropName || !amountPerRecipient || !csvData || !publicKey) {
      return NextResponse.json({ message: 'Missing required fields' }, { status: 400 });
    }

    if (recipientCount === 0) {
      return NextResponse.json({ message: 'No recipients found in CSV' }, { status: 400 });
    }

    // Validate amount
    if (isNaN(parseFloat(amountPerRecipient)) || parseFloat(amountPerRecipient) <= 0) {
      return NextResponse.json({ message: 'Invalid amount per recipient' }, { status: 400 });
    }

    // In production: Process airdrop, create transactions, store in DB
    const totalAmount = (parseFloat(amountPerRecipient) * recipientCount).toString();

    return NextResponse.json({
      success: true,
      data: {
        campaignId: `airdrop_${Date.now()}`,
        name: airdropName,
        recipients: recipientCount,
        amountPerRecipient,
        totalAmount,
      },
      message: 'Airdrop campaign created successfully',
    });
  } catch (error) {
    console.error('Airdrop creation error:', error);
    return NextResponse.json(
      { message: error instanceof Error ? error.message : 'Failed to create airdrop' },
      { status: 500 }
    );
  }
}
