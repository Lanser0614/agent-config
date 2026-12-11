<?php

declare(strict_types=1);

use Illuminate\Database\Connection;

final class OrderWriter
{
    public function __construct(
        private readonly Connection $database,
        private readonly Closure $dispatch,
    ) {}

    public function create(int $id): void
    {
        $this->database->transaction(function () use ($id): void {
            $this->database->table('orders')->insert(['id' => $id]);
            ($this->dispatch)($id);
        });
    }
}
