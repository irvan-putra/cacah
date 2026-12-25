/*******************************************************************************
 * Copyright (c) 2009, 2026 Mountainminds GmbH & Co. KG and Contributors
 * This program and the accompanying materials are made available under
 * the terms of the Eclipse Public License 2.0 which is available at
 * https://www.eclipse.org/legal/epl-2.0
 *
 * SPDX-License-Identifier: EPL-2.0
 *
 *******************************************************************************/
package org.jacoco.core.internal.analysis.filter;

import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;

/**
 * Filters the close path that the Kotlin compiler inlines for
 * {@code kotlin.io.use}, when the block passed to it cannot throw.
 *
 * <p>
 * {@code use} is an inline function, so the call site carries both halves of
 * its {@code try}/{@code finally}: the normal close and a second copy of the
 * close behind the synthetic handler, which rethrows. The compiler gives the
 * second copy the caller's line number, so {@link KotlinInlineFilter} cannot
 * drop it - there is no generated line to key off - and the report charges
 * instructions that no call site can reach to the caller.
 *
 * <p>
 * The marker used here is the compiler's own: the inlined close is a call to
 * {@code kotlin.io.CloseableKt.closeFinally(Closeable, Throwable)}, which no
 * hand-written {@code try}/{@code finally} produces. A hand-written close calls
 * {@code close()} directly and stays measured. The pattern required is the
 * second such call, followed by the rethrow, with nothing in front of it but
 * the handler's own stores and loads.
 */
final class KotlinUseCloseFilter implements IFilter {

	private static final String OWNER = "kotlin/io/CloseableKt";
	private static final String NAME = "closeFinally";
	private static final String DESC = "(Ljava/io/Closeable;Ljava/lang/Throwable;)V";

	public void filter(final MethodNode methodNode,
			final IFilterContext context, final IFilterOutput output) {
		// The inlined close always appears twice: once on the normal path and
		// once behind the handler. A single call is not this shape.
		if (closeFinallyCalls(methodNode) < 2) {
			return;
		}
		for (AbstractInsnNode i = methodNode.instructions
				.getFirst(); i != null; i = i.getNext()) {
			if (!isCloseFinally(i)) {
				continue;
			}
			final AbstractInsnNode rethrow = rethrowAfter(i);
			if (rethrow == null) {
				continue;
			}
			final AbstractInsnNode start = blockStart(i);
			if (start == null) {
				continue;
			}
			output.ignore(start, rethrow);
		}
	}

	private static int closeFinallyCalls(final MethodNode methodNode) {
		int count = 0;
		for (AbstractInsnNode i = methodNode.instructions
				.getFirst(); i != null; i = i.getNext()) {
			if (isCloseFinally(i)) {
				count++;
			}
		}
		return count;
	}

	private static boolean isCloseFinally(final AbstractInsnNode i) {
		if (i.getOpcode() != Opcodes.INVOKESTATIC) {
			return false;
		}
		final MethodInsnNode m = (MethodInsnNode) i;
		return OWNER.equals(m.owner) && NAME.equals(m.name)
				&& DESC.equals(m.desc);
	}

	/**
	 * @return the {@code ATHROW} that ends the handler block, or
	 *         <code>null</code> when the call is the normal-path close.
	 */
	private static AbstractInsnNode rethrowAfter(final AbstractInsnNode call) {
		final AbstractInsnNode load = next(call);
		if (load == null || load.getOpcode() != Opcodes.ALOAD) {
			return null;
		}
		final AbstractInsnNode throwNode = next(load);
		if (throwNode == null || throwNode.getOpcode() != Opcodes.ATHROW) {
			return null;
		}
		return throwNode;
	}

	/**
	 * Walks back from the close to the first instruction of the handler block.
	 * Everything between must be the handler's own stores and loads and the
	 * rethrow of the block's exception; anything else means this is not the
	 * inlined shape and is left alone.
	 */
	private static AbstractInsnNode blockStart(final AbstractInsnNode call) {
		AbstractInsnNode start = null;
		boolean sawStore = false;
		for (AbstractInsnNode i = previous(call); i != null; i = previous(i)) {
			final int opcode = i.getOpcode();
			if (opcode == -1) {
				continue;
			}
			if (opcode == Opcodes.ASTORE) {
				sawStore = true;
				start = i;
				continue;
			}
			if (opcode == Opcodes.ALOAD || opcode == Opcodes.ATHROW) {
				start = i;
				continue;
			}
			break;
		}
		return sawStore ? start : null;
	}

	private static AbstractInsnNode next(final AbstractInsnNode i) {
		AbstractInsnNode n = i.getNext();
		while (n != null && n.getOpcode() == -1) {
			n = n.getNext();
		}
		return n;
	}

	private static AbstractInsnNode previous(final AbstractInsnNode i) {
		AbstractInsnNode n = i.getPrevious();
		while (n != null && n.getOpcode() == -1) {
			n = n.getPrevious();
		}
		return n;
	}

}
